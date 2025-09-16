export function initAppointmentBooking() {

  const specialtySelect = document.getElementById('specialty-select');
  const doctorSelect = document.getElementById('doctor-select');
  const selectedDateInput = document.getElementById('selected-date');
  const selectedTimeInput = document.getElementById('selected-time');
  const calendarContainer = document.getElementById('calendar-days');
  const timeSlotsContainer = document.getElementById('available-times');
  const morningTimesContainer = document.getElementById('morning-times');
  const afternoonTimesContainer = document.getElementById('afternoon-times');
  const submitButton = document.getElementById('submit-button');
  const calendarWrapper = document.querySelector('.bg-white.rounded-lg.shadow-sm.p-4');
  const appointmentForm = document.getElementById('appointment-form');
  const toastNotification = document.getElementById('toast-notification');
  const toastMessage = document.getElementById('toast-message');
  const toastClose = document.getElementById('toast-close');
  const formLoading = document.getElementById('form-loading');


  let currentDate = new Date();
  let selectedDate = null;
  let availableDates = [];

  const initialDoctors = Array.from(doctorSelect?.options || []).map(opt => ({
    id: opt.value,
    name: opt.textContent
  }));

  console.log('Initializing appointment booking...');
  console.log('specialtySelect:', specialtySelect);
  console.log('doctorSelect:', doctorSelect);
  console.log('selectedDateInput:', selectedDateInput);
  console.log('selectedTimeInput:', selectedTimeInput);
  console.log('submitButton:', submitButton);
  console.log('calendarWrapper:', calendarWrapper);
  console.log('appointmentForm:', appointmentForm);
  console.log('initialDoctors:', initialDoctors);

  if (!appointmentForm || !specialtySelect || !doctorSelect || !selectedDateInput || !selectedTimeInput || !submitButton) {
    console.error('Critical elements missing, cannot initialize appointment booking');
    return;
  }

  function showToast(message) {
    if (toastNotification && toastMessage) {
      toastMessage.textContent = message;
      toastNotification.classList.remove('hidden');
      setTimeout(() => {
        toastNotification.classList.add('hidden');
      }, 3000);
    }
  }

  toastClose?.addEventListener('click', () => {
    toastNotification.classList.add('hidden');
  });

  function updateSubmitButton() {
    const errors = [];
    if (!specialtySelect.value) errors.push('Vui lòng chọn chuyên khoa.');
    if (!doctorSelect.value) errors.push('Vui lòng chọn bác sĩ.');
    if (!selectedDateInput.value) errors.push('Vui lòng chọn ngày khám.');
    if (!selectedTimeInput.value) errors.push('Vui lòng chọn giờ khám.');

    console.log('Validation:', {
      specialty: specialtySelect.value,
      doctor: doctorSelect.value,
      date: selectedDateInput.value,
      time: selectedTimeInput.value
    });

    if (errors.length) {
      submitButton.disabled = true;
      console.warn('Submit button disabled due to:', errors.join(', '));
      showToast(errors.join(' '));
    } else {
      submitButton.disabled = false;
      console.log('Submit button enabled');
    }
  }

  function renderCalendar() {
    if (!calendarContainer || !calendarWrapper) {
      console.error('calendarContainer or calendarWrapper not found');
      return;
    }

    if (!doctorSelect.value) {
      calendarWrapper.classList.add('hidden');
      calendarContainer.innerHTML = '<p class="text-gray-500">Vui lòng chọn bác sĩ.</p>';
      updateSubmitButton();
      return;
    } else {
      calendarWrapper.classList.remove('hidden');
    }

    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const firstDay = new Date(year, month, 1).getDay();
    const daysInPrevMonth = new Date(year, month, 0).getDate();

    document.getElementById('current-month').textContent = `Tháng ${month + 1}, ${year}`;

    let html = '';

    for (let i = 0; i < firstDay; i++) {
      html += `<div class="h-10 p-1 text-center text-gray-300 flex items-center justify-center text-sm">${daysInPrevMonth - firstDay + i + 1}</div>`;
    }

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    for (let day = 1; day <= daysInMonth; day++) {
      const date = new Date(year, month, day);
      const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
      const isPast = date < today;
      const isAvailable = availableDates.includes(dateStr);
      const isSelected = selectedDate === dateStr;

      let classes = 'h-10 p-1 text-center rounded flex items-center justify-center text-sm';

      if (isSelected) {
        classes += ' bg-blue-500 text-white font-medium border border-blue-300';
      } else if (isAvailable && !isPast) {
        classes += ' bg-blue-100 hover:bg-blue-500 text-blue-700 hover:text-white rounded cursor-pointer transition-colors';
      } else {
        classes += ' text-gray-400 bg-gray-50 cursor-not-allowed';
      }

      html += `<div class="${classes}" ${isAvailable && !isPast ? `onclick="selectDate('${dateStr}')"` : ''} data-date="${dateStr}">${day}</div>`;
    }

    const totalCells = firstDay + daysInMonth;
    for (let i = 1; i <= (35 - totalCells); i++) {
      html += `<div class="h-10 p-1 text-center text-gray-300 flex items-center justify-center text-sm">${i}</div>`;
    }

    calendarContainer.innerHTML = html;
    updateSubmitButton();
  }

  function updateAvailableDates() {
    const doctorId = doctorSelect?.value;
    if (!doctorId) {
      calendarContainer.innerHTML = '<p class="text-gray-500">Vui lòng chọn bác sĩ.</p>';
      if (calendarWrapper) calendarWrapper.classList.add('hidden');
      morningTimesContainer.innerHTML = '';
      afternoonTimesContainer.innerHTML = '';
      submitButton.disabled = true;
      updateSubmitButton();
      return;
    }

    if (calendarWrapper) calendarWrapper.classList.remove('hidden');
    calendarContainer.innerHTML = `<div class="col-span-7 flex justify-center py-4">
      <div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
    </div>`;

    console.log('Fetching available dates for doctorId:', doctorId);
    fetch(`/api/available_dates/${doctorId}`)
      .then(res => {
        console.log('API response status:', res.status);
        if (!res.ok) throw new Error(`Lỗi API: ${res.status}`);
        return res.json();
      })
      .then(dates => {
        console.log('Available dates:', dates);
        availableDates = dates || [];
        renderCalendar();
      })
      .catch(err => {
        console.error('Failed to load dates:', err);
        availableDates = [];
        renderCalendar();
        submitButton.disabled = true;
        showToast('Lỗi khi tải ngày khám');
        updateSubmitButton();
      });
  }

  window.selectDate = function (dateStr) {
    selectedDate = dateStr;
    selectedDateInput.value = dateStr;
    selectedTimeInput.value = '';
    renderCalendar();
    fetchAvailableTimes(doctorSelect.value, dateStr);
  };

  function fetchAvailableTimes(doctorId, dateStr) {
    if (!morningTimesContainer || !afternoonTimesContainer) {
        console.error('morningTimesContainer or afternoonTimesContainer not found');
        return;
    }

    // Hiển thị loading state
    morningTimesContainer.innerHTML = '<div class="col-span-7 flex justify-center py-4"><div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div></div>';
    afternoonTimesContainer.innerHTML = '';

    console.log('Fetching available times for doctorId:', doctorId, 'date:', dateStr);
    fetch(`/api/available_times/${doctorId}/${dateStr}`)
        .then(res => {
            console.log('API response status:', res.status);
            if (!res.ok) throw new Error(`Lỗi API: ${res.status}`);
            return res.json();
        })
        .then(data => {
            console.log('Available times data:', data);
            const availableTimes = data.available || [];
            const bookedTimes = data.booked || [];
            const confirmedTimes = data.confirmed || [];

            const allTimes = [
                "07:00", "07:15", "07:30", "07:45",
                "08:00", "08:15", "08:30", "08:45",
                "09:00", "09:15", "09:30", "09:45",
                "10:00", "10:15", "10:30", "10:45",
                "11:00", "11:15", "11:30", "11:45",
                "13:30", "13:45", "14:00", "14:15",
                "14:30", "14:45", "15:00", "15:15",
                "15:30", "15:45", "16:00", "16:15",
                "16:30", "16:45", "17:00"
            ];
            const morningTimes = allTimes.slice(0, 20);
            const afternoonTimes = allTimes.slice(20);

            morningTimesContainer.innerHTML = '';
            afternoonTimesContainer.innerHTML = '';

            if (morningTimes.length === 0) {
                morningTimesContainer.innerHTML = '<p class="text-gray-500">Không có khung giờ trống</p>';
            } else {
                morningTimes.forEach(time => {
                    const btn = document.createElement('button');
                    btn.type = 'button';
                    btn.textContent = time;
                    const isAvailable = availableTimes.includes(time);
                    const isBooked = bookedTimes.includes(time);
                    const isConfirmed = confirmedTimes.includes(time);

                    // Chỉ disable nếu confirmed, cho phép pending (booked)
                    btn.disabled = isConfirmed;

                    let btnClass = 'px-4 py-2 rounded-lg transition-colors';
                    if (isConfirmed) {
                        btnClass += ' bg-gray-200 text-gray-500 cursor-not-allowed';
                        btn.title = 'Không thể đặt - Đã xác nhận';
                    } else if (isBooked) {
                        btnClass += ' bg-yellow-100 text-yellow-700 hover:bg-yellow-200';
                        btn.title = 'Đang chờ xác nhận - Có thể đặt';
                    } else if (isAvailable) {
                        btnClass += ' bg-blue-100 text-blue-700 hover:bg-blue-500 hover:text-white';
                        btn.title = 'Có thể đặt';
                    } else {
                        btnClass += ' bg-gray-200 text-gray-500 cursor-not-allowed';
                        btn.title = 'Không khả dụng';
                    }

                    btn.className = btnClass;

                    btn.addEventListener('click', () => {
                        if (!isConfirmed) {  // Cho phép cả available và booked
                            document.querySelectorAll('#morning-times button, #afternoon-times button').forEach(b => {
                                b.classList.remove('bg-blue-500', 'text-white', 'bg-yellow-300');
                                if (b.disabled) {
                                    b.classList.add('bg-gray-200', 'text-gray-500');
                                } else if (bookedTimes.includes(b.textContent)) {
                                    b.classList.add('bg-yellow-100', 'text-yellow-700');
                                } else {
                                    b.classList.add('bg-blue-100', 'text-blue-700');
                                }
                            });

                            if (isBooked) {
                                btn.classList.remove('bg-yellow-100', 'text-yellow-700');
                                btn.classList.add('bg-yellow-300', 'text-white');
                            } else {
                                btn.classList.remove('bg-blue-100', 'text-blue-700');
                                btn.classList.add('bg-blue-500', 'text-white');
                            }

                            selectedTimeInput.value = time;
                            updateSubmitButton();
                        }
                    });
                    morningTimesContainer.appendChild(btn);
                });
            }

            if (afternoonTimes.length === 0) {
                afternoonTimesContainer.innerHTML = '<p class="text-gray-500">Không có khung giờ trống</p>';
            } else {
                afternoonTimes.forEach(time => {
                    const btn = document.createElement('button');
                    btn.type = 'button';
                    btn.textContent = time;
                    const isAvailable = availableTimes.includes(time);
                    const isBooked = bookedTimes.includes(time);
                    const isConfirmed = confirmedTimes.includes(time);

                    // Chỉ disable nếu confirmed, cho phép pending (booked)
                    btn.disabled = isConfirmed;

                    let btnClass = 'px-4 py-2 rounded-lg transition-colors';
                    if (isConfirmed) {
                        btnClass += ' bg-gray-200 text-gray-500 cursor-not-allowed';
                        btn.title = 'Không thể đặt - Đã xác nhận';
                    } else if (isBooked) {
                        btnClass += ' bg-yellow-100 text-yellow-700 hover:bg-yellow-200';
                        btn.title = 'Đang chờ xác nhận - Có thể đặt';
                    } else if (isAvailable) {
                        btnClass += ' bg-blue-100 text-blue-700 hover:bg-blue-500 hover:text-white';
                        btn.title = 'Có thể đặt';
                    } else {
                        btnClass += ' bg-gray-200 text-gray-500 cursor-not-allowed';
                        btn.title = 'Không khả dụng';
                    }

                    btn.className = btnClass;

                    btn.addEventListener('click', () => {
                        if (!isConfirmed) {  // Cho phép cả available và booked
                            document.querySelectorAll('#morning-times button, #afternoon-times button').forEach(b => {
                                b.classList.remove('bg-blue-500', 'text-white', 'bg-yellow-300');
                                if (b.disabled) {
                                    b.classList.add('bg-gray-200', 'text-gray-500');
                                } else if (bookedTimes.includes(b.textContent)) {
                                    b.classList.add('bg-yellow-100', 'text-yellow-700');
                                } else {
                                    b.classList.add('bg-blue-100', 'text-blue-700');
                                }
                            });

                            if (isBooked) {
                                btn.classList.remove('bg-yellow-100', 'text-yellow-700');
                                btn.classList.add('bg-yellow-300', 'text-white');
                            } else {
                                btn.classList.remove('bg-blue-100', 'text-blue-700');
                                btn.classList.add('bg-blue-500', 'text-white');
                            }

                            selectedTimeInput.value = time;
                            updateSubmitButton();
                        }
                    });
                    afternoonTimesContainer.appendChild(btn);
                });
            }

            updateSubmitButton();
        })
        .catch(err => {
            console.error('Failed to load times:', err);
            morningTimesContainer.innerHTML = '<p class="text-red-500">Lỗi khi tải khung giờ. Vui lòng thử lại.</p>';
            afternoonTimesContainer.innerHTML = '';
            submitButton.disabled = true;
            showToast('Lỗi khi tải khung giờ');
            updateSubmitButton();
        });
}

  function resetDoctorSelect() {
    doctorSelect.innerHTML = '<option value="">-- Chọn bác sĩ --</option>';
    initialDoctors.forEach(doc => {
      if (doc.id) {
        const opt = document.createElement('option');
        opt.value = doc.id;
        opt.textContent = doc.name;
        doctorSelect.appendChild(opt);
      }
    });
  }

  specialtySelect?.addEventListener('change', () => {
    const id = specialtySelect.value;
    selectedDate = null;
    selectedDateInput.value = '';
    selectedTimeInput.value = '';
    morningTimesContainer.innerHTML = '';
    afternoonTimesContainer.innerHTML = '';
    availableDates = [];
    renderCalendar();
    submitButton.disabled = true;

    if (id) {
      console.log('Fetching doctors for specialtyId:', id);
      fetch(`/api/doctors/${id}`)
        .then(res => {
          console.log('API response status:', res.status);
          if (!res.ok) throw new Error(`Lỗi API: ${res.status}`);
          return res.json();
        })
        .then(data => {
          console.log('Doctors data:', data);
          doctorSelect.innerHTML = '<option value="">-- Chọn bác sĩ --</option>';
          if (data.length === 0) {
            doctorSelect.innerHTML = '<option value="">Không có bác sĩ</option>';
            console.warn('No doctors available for this specialty');
          } else {
            data.forEach(doc => {
              const opt = document.createElement('option');
              opt.value = doc.id;
              opt.textContent = doc.name;
              doctorSelect.appendChild(opt);
            });
          }
          updateSubmitButton();
        })
        .catch(err => {
          console.error('Failed to load doctors:', err);
          showToast('Lỗi khi tải danh sách bác sĩ');
          resetDoctorSelect();
          updateSubmitButton();
        });
    } else {
      resetDoctorSelect();
      updateSubmitButton();
    }
  });

  doctorSelect?.addEventListener('change', () => {
    const id = doctorSelect.value;
    selectedDate = null;
    selectedDateInput.value = '';
    selectedTimeInput.value = '';
    morningTimesContainer.innerHTML = '';
    afternoonTimesContainer.innerHTML = '';
    availableDates = [];
    if (id) {
      console.log('Fetching specialty for doctorId:', id);
      fetch(`/api/specialty/${id}`)
        .then(res => {
          console.log('API response status:', res.status);
          if (!res.ok) throw new Error(`Lỗi API: ${res.status}`);
          return res.json();
        })
        .then(data => {
          console.log('Specialty data:', data);
          specialtySelect.value = data.id || '';
          updateAvailableDates();
        })
        .catch(err => {
          console.error('Failed to load specialty:', err);
          showToast('Lỗi khi tải chuyên khoa');
          specialtySelect.value = '';
          resetDoctorSelect();
          updateAvailableDates();
        });
    } else {
      specialtySelect.value = '';
      resetDoctorSelect();
      renderCalendar();
      updateSubmitButton();
    }
  });

  document.getElementById('prev-month')?.addEventListener('click', () => {
    currentDate.setMonth(currentDate.getMonth() - 1);
    updateAvailableDates();
  });

  document.getElementById('next-month')?.addEventListener('click', () => {
    currentDate.setMonth(currentDate.getMonth() + 1);
    updateAvailableDates();
  });

  appointmentForm.addEventListener('submit', (e) => {
    e.preventDefault();
    formLoading.classList.remove('hidden');
    console.log('Form submitted with data:', {
      specialty_id: specialtySelect.value,
      doctor_id: doctorSelect.value,
      selected_date: selectedDateInput.value,
      selected_time: selectedTimeInput.value
    });
    setTimeout(() => {
      appointmentForm.submit();
    }, 1000); // Simulate delay for loading effect
  });

  renderCalendar();
  updateSubmitButton();
}