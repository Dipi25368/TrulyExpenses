const loginPassword = document.querySelector("#passwordField");
const loginPasswordToggle = document.querySelector(".showPasswordToggle");

if (loginPassword && loginPasswordToggle) {
  loginPasswordToggle.addEventListener("click", () => {
    const visible = loginPassword.type === "password";
    loginPassword.type = visible ? "text" : "password";
    loginPasswordToggle.textContent = visible ? "Hide" : "Show";
  });
}
