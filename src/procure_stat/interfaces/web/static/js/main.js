// ProcureStat frontend entry point.

document.addEventListener("DOMContentLoaded", () => {
  document.documentElement.classList.add("js-enabled");

  const menu = document.querySelector(".navigation-menu");
  const toggle = document.querySelector(".navigation-toggle");

  if (!menu || !toggle) {
    return;
  }

  toggle.addEventListener("click", () => {
    const isOpen = menu.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", String(isOpen));
  });

  menu.querySelectorAll(".navigation a").forEach((link) => {
    link.addEventListener("click", () => {
      menu.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    });
  });
});
