"use strict";

const section = document.querySelector(".start-section");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const finePointer = window.matchMedia("(pointer: fine)");

if (section && !reducedMotion.matches && finePointer.matches) {
  let currentX = 50;
  let currentY = 50;
  let targetX = 50;
  let targetY = 50;
  let animationFrame = null;

  function animateLight() {
    currentX += (targetX - currentX) * 0.1;
    currentY += (targetY - currentY) * 0.1;
    section.style.setProperty("--pointer-x", `${currentX}%`);
    section.style.setProperty("--pointer-y", `${currentY}%`);

    if (Math.abs(targetX - currentX) + Math.abs(targetY - currentY) > 0.1) {
      animationFrame = requestAnimationFrame(animateLight);
    } else {
      animationFrame = null;
    }
  }

  function setTarget(x, y) {
    targetX = x;
    targetY = y;
    if (animationFrame === null) animationFrame = requestAnimationFrame(animateLight);
  }

  section.addEventListener("pointermove", (event) => {
    if (reducedMotion.matches) return;
    const bounds = section.getBoundingClientRect();
    setTarget(
      Math.max(0, Math.min(100, ((event.clientX - bounds.left) / bounds.width) * 100)),
      Math.max(0, Math.min(100, ((event.clientY - bounds.top) / bounds.height) * 100))
    );
  }, { passive: true });

  section.addEventListener("pointerleave", () => setTarget(50, 50));
  reducedMotion.addEventListener("change", (event) => {
    if (event.matches && animationFrame !== null) {
      cancelAnimationFrame(animationFrame);
      animationFrame = null;
      section.style.removeProperty("--pointer-x");
      section.style.removeProperty("--pointer-y");
    }
  });
}
