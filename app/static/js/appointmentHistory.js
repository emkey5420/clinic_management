export function initAppointmentHistory() {
  const appointmentTable = document.getElementById('appointment-table');
  const cancelModal = document.getElementById('cancel-modal');
  const modalCancelNo = document.getElementById('modal-cancel-no');
  const modalCancelYes = document.getElementById('modal-cancel-yes');
  const toastNotification = document.getElementById('toast-notification');
  const toastMessage = document.getElementById('toast-message');
  const toastClose = document.getElementById('toast-close');

  let currentAppointmentId = null;

  if (!appointmentTable) {
    console.log('Appointment table not found, skipping initialization');
    return;
  }
  function showToast(message, type = 'success') {
    if (toastNotification && toastMessage) {
      toastMessage.textContent = message;
      toastNotification.classList.remove('hidden');
      toastNotification.querySelector('div').classList.remove('bg-green-500', 'bg-red-500');
      toastNotification.querySelector('div').classList.add(type === 'success' ? 'bg-green-500' : 'bg-red-500');
      setTimeout(() => {
        toastNotification.classList.add('hidden');
      }, 3000);
    }
  }

  function fetchAppointments() {
    appointmentTable.innerHTML = '<tr><td colspan="6" class="text-center py-4"><div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500 mx-auto"></div></td></tr>';
    fetch('/api/appointments')
      .then(res => {
        if (!res.ok) throw new Error(`Lỗi API: ${res.status}`);
        return res.json();
      })
      .then(data => {
        console.log('Appointments:', data);
        appointmentTable.innerHTML = '';
        if (data.length === 0) {
          appointmentTable.innerHTML = '<tr><td colspan="6" class="text-center text-gray-500 py-4">Không có lịch khám nào.</td></tr>';
          return;
        }
        data.forEach(appointment => {
          const row = document.createElement('tr');
          row.innerHTML = `
            <td class="px-4 py-2 text-gray-700">${appointment.specialty_name}</td>
            <td class="px-4 py-2 text-gray-700">${appointment.doctor_name}</td>
            <td class="px-4 py-2 text-gray-700">${appointment.date}</td>
            <td class="px-4 py-2 text-gray-700">${appointment.time}</td>
            <td class="px-4 py-2 text-gray-700">${appointment.status === 'pending' ? 'Chờ xác nhận' : appointment.status === 'cancelled' ? 'Đã hủy' :appointment.status === 'confirmed' ? 'Đã xác nhận' : appointment.status === 'completed' ? 'Đã hoàn thành':'Không đến'}</td>
            <td class="px-4 py-2">
              ${appointment.status === 'pending' ? `<button class="cancel-button px-3 py-1 bg-red-100 text-red-700 rounded-lg hover:bg-red-200 transition" data-id="${appointment.id}">Hủy</button>` : ''}
            </td>
          `;
          appointmentTable.appendChild(row);
        });

        document.querySelectorAll('.cancel-button').forEach(button => {
          button.addEventListener('click', () => {
            currentAppointmentId = button.getAttribute('data-id');
            cancelModal.classList.remove('hidden');
          });
        });
      })
      .catch(err => {
        console.error('Failed to load appointments:', err);
        appointmentTable.innerHTML = '<tr><td colspan="6" class="text-center text-red-500 py-4">Lỗi khi tải lịch khám. Vui lòng thử lại.</td></tr>';
        showToast('Lỗi khi tải lịch khám', 'error');
      });
  }

  modalCancelNo?.addEventListener('click', () => {
    cancelModal.classList.add('hidden');
    currentAppointmentId = null;
  });

  modalCancelYes?.addEventListener('click', () => {
    if (currentAppointmentId) {
      fetch(`/api/appointments/cancel/${currentAppointmentId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      })
        .then(res => {
          if (!res.ok) throw new Error(`Lỗi API: ${res.status}`);
          return res.json();
        })
        .then(data => {
          cancelModal.classList.add('hidden');
          showToast('Hủy lịch khám thành công', 'success');
          fetchAppointments();
        })
        .catch(err => {
          console.error('Failed to cancel appointment:', err);
          showToast('Lỗi khi hủy lịch khám', 'error');
        });
      currentAppointmentId = null;
    }
  });

  toastClose?.addEventListener('click', () => {
    toastNotification.classList.add('hidden');
  });

  fetchAppointments();
}