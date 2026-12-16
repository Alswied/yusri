// Both gestures use the same document position. No nested vertical scroll area.
const story = document.querySelector('.story');
const screenPanel = story.querySelector('.stick');
const compact = matchMedia('(max-width:900px)');
const progress = document.createElement('div');
progress.className = 'progress';
steps.forEach(() => progress.append(document.createElement('i')));
captions.after(progress);
let current = -1;
function followStory() {
  const centre = innerHeight * .5;
  const index = steps.findIndex(step => step.getBoundingClientRect().bottom > centre);
  const next = index < 0 ? steps.length - 1 : index;
  if (next === current) return;
  current = next;
  [steps, shots, caps, Array.from(progress.children)].forEach(group =>
    group.forEach((element, i) => element.classList.toggle('on', i === current)));
}
addEventListener('scroll', followStory, {passive:true});
addEventListener('resize', followStory);
followStory();

let start;
screenPanel.addEventListener('touchstart', event => {
  start = event.touches.length === 1 ? event.touches[0] : null;
}, {passive:true});
screenPanel.addEventListener('touchcancel', () => start = null);
screenPanel.addEventListener('touchend', event => {
  if (!start || !compact.matches) return;
  const dx = event.changedTouches[0].clientX - start.clientX;
  const dy = event.changedTouches[0].clientY - start.clientY;
  start = null;
  if (Math.abs(dx) < Math.max(38, Math.abs(dy) * 1.5)) return;
  const direction = document.dir === 'rtl' ? 1 : -1;
  const next = steps[current + Math.sign(dx) * direction];
  if (!next) return;
  const rect = next.getBoundingClientRect();
  const top = rect.top + Math.min(rect.height / 2, innerHeight * .31) - innerHeight / 2;
  scrollBy({top, behavior:calm ? 'instant' : 'smooth'});
}, {passive:true});

// One timeline per result keeps the count and the chart in lockstep.
function prepareMetric(value) {
  const target = Number(value.dataset.count);
  const grid = value.closest('.big').parentElement.querySelector('[data-n]');
  const marks = [];
  if (grid) {
    grid.setAttribute('aria-hidden','true');
    for (let i = 0; i < Number(grid.dataset.n); i++) {
      const mark = document.createElement('i');
      marks.push(mark);
      grid.append(mark);
    }
  }
  value.style.setProperty('--digits', String(target).length + 'ch');
  let shown = 0;
  function paint(n) {
    while (shown < n) marks[shown++]?.classList.add('f');
    value.textContent = String(n);
  }
  if (calm) return paint(target);
  // Keep the final figure available to screen readers throughout the animation.
  const finalText = document.createElement('span');
  finalText.className = 'accessible-total';
  finalText.textContent = String(target);
  value.before(finalText);
  value.setAttribute('aria-hidden', 'true');
  value.textContent = '0';
  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    observer.disconnect();
    const begin = performance.now();
    function frame(time) {
      const t = Math.max(0, Math.min(1, (time - begin) / 1350));
      const n = Math.round(target * t * t * (3 - 2 * t));
      if (shown !== n) paint(n);
      if (t < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }, {threshold:.28});
  observer.observe(value.closest('.big').parentElement);
}
document.querySelectorAll('[data-count]').forEach(prepareMetric);
