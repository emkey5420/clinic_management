export function initFormValidation() {
  // Appointment form elements
  const dobInput = document.getElementById('dob');
  const phoneInput = document.getElementById('phone');
  const emailInput = document.getElementById('email');
  const fullNameInput = document.getElementById('full_name');
  const genderSelect = document.getElementById('gender');
  const addressInput = document.getElementById('address');
  const confirmButton = document.querySelector('#appointment-form button[type="submit"]');
  const appointmentForm = document.getElementById('appointment-form');
  const toastNotification = document.getElementById('toast-notification');
  const toastMessage = document.getElementById('toast-message');
  const toastClose = document.getElementById('toast-close');
  const formLoading = document.getElementById('form-loading');

  // Register form elements
  const registerForm = document.getElementById('register-form');
  const usernameInput = document.getElementById('username');
  const registerEmailInput = document.getElementById('email');
  const registerPhoneInput = document.getElementById('phone');
  const passwordInput = document.getElementById('password');
  const confirmPasswordInput = document.getElementById('confirm_password');
  const registerSubmitButton = document.getElementById('submit-button');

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

  function showError(input, message) {
    const errorElement = document.querySelector(`.error-${input.id}`);
    if (errorElement) {
      errorElement.textContent = message;
      errorElement.classList.remove('hidden');
      showToast(message);
    }
  }

  function clearError(input) {
    const errorElement = document.querySelector(`.error-${input.id}`);
    if (errorElement) {
      errorElement.textContent = '';
      errorElement.classList.add('hidden');
    }
  }

  // Appointment form validations
  function validateDOB() {
    if (!dobInput) return true;
    const dobValue = dobInput.value;
    if (!dobValue) {
      showError(dobInput, 'Vui lòng nhập ngày sinh.');
      return false;
    }
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const dobDate = new Date(dobValue);
    if (dobDate > today) {
      showError(dobInput, 'Ngày sinh không được sau ngày hiện tại.');
      console.error('Invalid DOB:', dobValue);
      return false;
    }
    clearError(dobInput);
    return true;
  }

  function validatePhone() {
    if (!phoneInput) return true;
    const phoneValue = phoneInput.value.trim();
    const phoneRegex = /^\d{10}$/;
    if (!phoneValue) {
      showError(phoneInput, 'Vui lòng nhập số điện thoại.');
      return false;
    }
    if (!phoneRegex.test(phoneValue)) {
      showError(phoneInput, 'Số điện thoại phải có đúng 10 số.');
      console.error('Invalid phone:', phoneValue);
      return false;
    }
    clearError(phoneInput);
    return true;
  }

  function validateEmail() {
    if (!emailInput) return true;
    const emailValue = emailInput.value.trim();
    if (!emailValue) {
      clearError(emailInput);
      return true;
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(emailValue)) {
      showError(emailInput, 'Vui lòng nhập email hợp lệ.');
      console.error('Invalid email:', emailValue);
      return false;
    }
    clearError(emailInput);
    return true;
  }

  function validateFullName() {
    if (!fullNameInput) return true;
    const fullNameValue = fullNameInput.value.trim();
    if (!fullNameValue) {
      showError(fullNameInput, 'Vui lòng nhập họ và tên.');
      return false;
    }
    clearError(fullNameInput);
    return true;
  }

  function validateGender() {
    if (!genderSelect) return true;
    const genderValue = genderSelect.value;
    if (!genderValue) {
      showError(genderSelect, 'Vui lòng chọn giới tính.');
      return false;
    }
    clearError(genderSelect);
    return true;
  }

  function validateAddress() {
    if (!addressInput) return true;
    const addressValue = addressInput.value.trim();
    if (!addressValue) {
      showError(addressInput, 'Vui lòng nhập địa chỉ.');
      return false;
    }
    clearError(addressInput);
    return true;
  }

//  function updateSubmitButton() {
//    const errors = [];
//    if (!specialtySelect.value) errors.push('Vui lòng chọn chuyên khoa.');
//    if (!doctorSelect.value) errors.push('Vui lòng chọn bác sĩ.');
//    if (!selectedDateInput.value) errors.push('Vui lòng chọn ngày khám.');
//    if (!selectedTimeInput.value) errors.push('Vui lòng chọn giờ khám.');
//
//    console.log('Validation:', {
//      specialty: specialtySelect.value,
//      doctor: doctorSelect.value,
//      date: selectedDateInput.value,
//      time: selectedTimeInput.value
//    });
//
//    if (errors.length) {
//      submitButton.disabled = true;
//      console.warn('Submit button disabled due to:', errors.join(', '));
//      showToast(errors.join(' '));
//    } else {
//      submitButton.disabled = false;
//      console.log('Submit button enabled');
//    }
//  }


  function updateConfirmButton() {
    if (!confirmButton) return;
    const isValid = validateFullName() && validateGender() && validateDOB() && validatePhone() && validateEmail() && validateAddress();
    confirmButton.disabled = !isValid;
  }

  // Register form validations
  function validateUsername() {
    if (!usernameInput) return true;
    const usernameValue = usernameInput.value.trim();
    if (!usernameValue) {
      showError(usernameInput, 'Vui lòng nhập tên đăng nhập.');
      return false;
    }
    clearError(usernameInput);
    return true;
  }

  function validateRegisterEmail() {
    if (!registerEmailInput) return true;
    const emailValue = registerEmailInput.value.trim();
    if (!emailValue) {
      showError(registerEmailInput, 'Vui lòng nhập email.');
      return false;
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(emailValue)) {
      showError(registerEmailInput, 'Vui lòng nhập email hợp lệ.');
      console.error('Invalid email:', emailValue);
      return false;
    }
    clearError(registerEmailInput);
    return true;
  }

  function validateRegisterPhone() {
    if (!registerPhoneInput) return true;
    const phoneValue = registerPhoneInput.value.trim();
    if (!phoneValue) {
      showError(registerPhoneInput, 'Vui lòng nhập số điện thoại.');
      return false;
    }
    const phoneRegex = /^\d{10}$/;
    if (!phoneRegex.test(phoneValue)) {
      showError(registerPhoneInput, 'Số điện thoại phải có đúng 10 số.');
      console.error('Invalid phone:', phoneValue);
      return false;
    }
    clearError(registerPhoneInput);
    return true;
  }

  function validatePassword() {
    if (!passwordInput) return true;
    const passwordValue = passwordInput.value.trim();
    if (!passwordValue) {
      showError(passwordInput, 'Vui lòng nhập mật khẩu.');
      return false;
    }
    clearError(passwordInput);
    return true;
  }

  function validateConfirmPassword() {
    if (!confirmPasswordInput) return true;
    const passwordValue = passwordInput.value.trim();
    const confirmPasswordValue = confirmPasswordInput.value.trim();
    if (!confirmPasswordValue) {
      showError(confirmPasswordInput, 'Vui lòng nhập lại mật khẩu.');
      return false;
    }
    if (passwordValue !== confirmPasswordValue) {
      showError(confirmPasswordInput, 'Mật khẩu không khớp.');
      return false;
    }
    clearError(confirmPasswordInput);
    return true;
  }

  function updateRegisterSubmitButton() {
    if (!registerSubmitButton) return;
    const isValid = validateUsername() && validateRegisterEmail() && validateRegisterPhone() && validatePassword() && validateConfirmPassword();
    registerSubmitButton.disabled = !isValid;
  }

  // Event listeners for appointment form
  if (dobInput) {
    dobInput.addEventListener('input', () => {
      validateDOB();
      updateConfirmButton();
    });
  }

  if (phoneInput) {
    phoneInput.addEventListener('input', () => {
      validatePhone();
      updateConfirmButton();
    });
  }

  if (emailInput) {
    emailInput.addEventListener('input', () => {
      validateEmail();
      updateConfirmButton();
    });
  }

  if (fullNameInput) {
    fullNameInput.addEventListener('input', () => {
      validateFullName();
      updateConfirmButton();
    });
  }

  if (genderSelect) {
    genderSelect.addEventListener('change', () => {
      validateGender();
      updateConfirmButton();
    });
  }

  if (addressInput) {
    addressInput.addEventListener('input', () => {
      validateAddress();
      updateConfirmButton();
    });
  }

  // Handle form submission with loading
  if (appointmentForm) {
    appointmentForm.addEventListener('submit', function (e) {
      e.preventDefault();
      let hasError = false;
      if (!validateFullName()) hasError = true;
      if (!validateGender()) hasError = true;
      if (!validateDOB()) hasError = true;
      if (!validatePhone()) hasError = true;
      if (!validateEmail()) hasError = true;
      if (!validateAddress()) hasError = true;

      if (!hasError) {
        formLoading.classList.remove('hidden');
        console.log('Submitting appointment form:', {
          full_name: fullNameInput.value,
          gender: genderSelect.value,
          phone: phoneInput.value,
          email: emailInput.value,
          dob: dobInput.value,
          address: addressInput.value
        });
        setTimeout(() => {
          appointmentForm.submit();
        }, 1000); // Simulate delay for loading effect
      }
    });
  }

  // Event listeners for register form
  if (usernameInput) {
    usernameInput.addEventListener('input', () => {
      validateUsername();
      updateRegisterSubmitButton();
    });
  }

  if (registerEmailInput) {
    registerEmailInput.addEventListener('input', () => {
      validateRegisterEmail();
      updateRegisterSubmitButton();
    });
  }

  if (registerPhoneInput) {
    registerPhoneInput.addEventListener('input', () => {
      validateRegisterPhone();
      updateRegisterSubmitButton();
    });
  }

  if (passwordInput) {
    passwordInput.addEventListener('input', () => {
      validatePassword();
      validateConfirmPassword();
      updateRegisterSubmitButton();
    });
  }

  if (confirmPasswordInput) {
    confirmPasswordInput.addEventListener('input', () => {
      validateConfirmPassword();
      updateRegisterSubmitButton();
    });
  }

  // Initial validation
  if (dobInput || phoneInput || emailInput || fullNameInput || genderSelect || addressInput) {
    updateConfirmButton();
  }

  if (usernameInput || registerEmailInput || registerPhoneInput || passwordInput || confirmPasswordInput) {
    updateRegisterSubmitButton();
  }

  // Form submission validation for register
  if (registerForm) {
    registerForm.addEventListener('submit', function (e) {
      let hasError = false;
      if (!validateUsername()) hasError = true;
      if (!validateRegisterEmail()) hasError = true;
      if (!validateRegisterPhone()) hasError = true;
      if (!validatePassword()) hasError = true;
      if (!validateConfirmPassword()) hasError = true;
      if (hasError) {
        e.preventDefault();
      }
    });
  }
}