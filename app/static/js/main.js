
import { initAppointmentBooking } from './appointmentBooking.js';
import { initRelativeForm } from './relativeForm.js';
import { initFormValidation } from './formValidation.js';
import { initDatePicker } from './datePicker.js';
import { initAuthToggle } from './authToggle.js';
import { initFlashMessages } from './flashMessages.js';
import { initAppointmentHistory } from './appointmentHistory.js';
document.addEventListener('DOMContentLoaded', () => {
  initAuthToggle();
  initFlashMessages();

  initRelativeForm();

  initDatePicker();

});

if (document.getElementById('appointment-form') && document.getElementById('specialty-select')) {
  initAppointmentBooking();
}
if (document.getElementById('appointment-table')) {
  initAppointmentHistory();
}
if (document.getElementById('appointment-form') || document.getElementById('register-form')) {
  initFormValidation();
}