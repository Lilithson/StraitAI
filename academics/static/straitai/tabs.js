// Keep the current course tab visible on narrow screens without moving the page.
const tab = document.querySelector(".tabs [aria-current]");
if (tab) {
  const strip = tab.parentElement;
  if (strip.scrollWidth > strip.clientWidth) {
    strip.scrollLeft = tab.getBoundingClientRect().left - strip.getBoundingClientRect().left
      - (strip.clientWidth - tab.offsetWidth) / 2;
  }
}
