document.querySelectorAll('[data-bs-toggle="collapse"]').forEach((toggle) => {
  const selector = toggle.getAttribute("data-bs-target");
  const target = selector ? document.querySelector(selector) : null;
  if (!target) return;

  toggle.addEventListener("click", () => {
    const expanded = target.classList.toggle("show");
    toggle.setAttribute("aria-expanded", String(expanded));
  });

  target.querySelectorAll('[data-bs-dismiss="offcanvas"]').forEach((closeButton) => {
    closeButton.addEventListener("click", () => {
      target.classList.remove("show");
      toggle.setAttribute("aria-expanded", "false");
    });
  });
});
