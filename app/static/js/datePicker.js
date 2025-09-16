export function initDatePicker() {
  document.querySelectorAll("input[type='date']").forEach(input => {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const todayStr = today.toISOString().split('T')[0];

    if (input.classList.contains("future-only")) {
      const tomorrow = new Date(today);
      tomorrow.setDate(tomorrow.getDate() + 1);
      input.min = tomorrow.toISOString().split('T')[0];
    } else if (input.classList.contains("past-only")) {
      input.max = todayStr;
    }

    const icon = input.nextElementSibling;
    if (icon && icon.tagName === 'SPAN') {
      icon.addEventListener('click', () => input.showPicker());
      icon.classList.remove('pointer-events-none');
      icon.classList.add('cursor-pointer', 'text-blue-500', 'hover:text-blue-700');
    }
  });
}