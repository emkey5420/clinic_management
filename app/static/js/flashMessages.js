export function initFlashMessages() {
  document.querySelectorAll('.flash-message').forEach(msg => {
    setTimeout(() => {
      msg.classList.add('opacity-0');
      setTimeout(() => msg.remove(), 1000);
    }, 4000);
  });

  document.querySelectorAll('.close-flash').forEach(btn => {
    btn.addEventListener('click', e => {
      const msg = e.target.closest('.flash-message');
      msg.classList.add('opacity-0');
      setTimeout(() => msg.remove(), 500);
    });
  });
}