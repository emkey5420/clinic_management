//gợi ý điền các bệnh nhân đã nhập trước đó, (hiện tại chưa dùng đến)
export function initRelativeForm() {
  const relativeSelect = document.getElementById('relative-select');
  relativeSelect?.addEventListener('change', function () {
    const selected = this.options[this.selectedIndex];
    if (!selected.value) return;
    ['full_name', 'gender', 'dob', 'phone', 'email', 'address'].forEach(field => {
      const input = document.getElementById(field);
      if (input) {
        input.value = selected.dataset[field] || '';
        if (field === 'dob') validateDOB();
        if (field === 'phone') validatePhone();
        if (field === 'email') validateEmail();
      }
    });
    updateConfirmButton();
  });
}