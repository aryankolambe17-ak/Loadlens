document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) lucide.createIcons();
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.querySelector(".main-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", () => {
      const open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }
  document.querySelectorAll(".toast button").forEach((button) => {
    button.addEventListener("click", () => button.closest(".toast").remove());
  });
});
