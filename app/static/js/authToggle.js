export function initAuthToggle() {
  const loginTab = document.getElementById('login-tab');
  const registerTab = document.getElementById('register-tab');
  const loginForm = document.getElementById('login-form');
  const registerForm = document.getElementById('register-form');

  if (!loginTab || !registerTab || !loginForm || !registerForm) return;

  const loginToggleText = document.getElementById('login-toggle-text');
  const registerToggleText = document.getElementById('register-toggle-text');

  function switchTab(isLogin) {
    loginForm.classList.toggle('hidden', !isLogin);
    registerForm.classList.toggle('hidden', isLogin);
    loginTab.classList.toggle('text-blue-600', isLogin);
    loginTab.classList.toggle('border-blue-600', isLogin);
    registerTab.classList.toggle('text-blue-600', !isLogin);
    registerTab.classList.toggle('border-blue-600', !isLogin);
  }

  loginTab.addEventListener('click', () => switchTab(true));
  registerTab.addEventListener('click', () => switchTab(false));
  if (loginToggleText) loginToggleText.addEventListener('click', () => switchTab(true));
  if (registerToggleText) registerToggleText.addEventListener('click', () => switchTab(false));
}