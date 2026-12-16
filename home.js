// The page remains the only vertical scroll surface. Each chapter occupies
// one interval, shared by scrolling, keyboard selection and a horizontal drag.
const family = document.querySelector('#family');
const story = family.querySelector('.story');
const steps = [...story.querySelectorAll('.step')];
const stage = family.querySelector('.wrap');
const rail = story.firstElementChild;
const device = document.createElement('div');
device.className = 'pad device';
const glass = document.createElement('div');
glass.className = 'glass';
device.append(glass);
story.append(device);
const progress = document.createElement('div');
progress.className = 'progress';
story.append(progress);
const demo = document.createElement('a');
demo.href = '#kids';
demo.textContent = family.dataset.demo + ' ↓';
demo.className = 'demo';
rail.append(demo);
const direction = document.dir === 'rtl' ? -1 : 1;
const buttons = [], dots = [], screens = [];
steps.forEach((step,i) => {
  const title = step.querySelector('h3');
  const label = title.textContent;
  const button = document.createElement('button');
  button.textContent = label;
  title.replaceChildren(button);
  const dot = document.createElement('button');
  dot.setAttribute('aria-label', label);
  dot.onclick = button.onclick = () => go(i);
  progress.append(dot);
  buttons.push(button);
  const phoneLayout = matchMedia("(max-width:900px)");
  const syncTitle = () => { button.disabled = phoneLayout.matches; };
  phoneLayout.addEventListener("change",syncTitle);
  syncTitle();
  dots.push(dot);
  const screen = step.querySelector('picture');
  glass.append(screen);
  screens.push(screen);
  step.querySelector('.pad').remove();
});
let selected = -1;
let startY = 0, stride = 0;
const clampIndex = i => Math.max(0, Math.min(steps.length - 1, i));
function select(i) {
  if (selected === i) return;
  selected = i;
  steps.forEach((step,n) => {
    const active = n === i;
    step.classList.toggle('on',active);
    buttons[n].setAttribute('aria-pressed',String(active));
    dots[n].setAttribute('aria-pressed',String(active));
    screens[n].setAttribute('aria-hidden',String(!active));
    screens[n].style.setProperty('--offset', (n-i)*direction);
  });
}
// A manual choice anchors the scroll mapping where the reader already is.
// The remaining chapters share the remaining runway in either direction.
let anchor = null;
function go(i) {
  const target = clampIndex(i);
  if (target === selected) return;
  select(target);
  anchor = { y: scrollY, chapter: target + .5 };
}
function readScroll() {
  if (!stride) return;
  const end = startY + stride * steps.length;
  let chapter = (scrollY - startY) / stride;
  if (anchor) {
    if (Math.abs(scrollY - anchor.y) < 1) return;
    if (scrollY < startY || scrollY > end) {
      // Keep the chosen slide while the section is still entering the viewport.
      if ((anchor.y < startY && scrollY < startY && scrollY > startY - innerHeight) ||
          (anchor.y > end && scrollY > end && scrollY < end + innerHeight)) return;
      anchor = null;
    } else {
      const pivot = Math.max(startY, Math.min(end, anchor.y));
      const delta = scrollY - pivot;
      chapter = delta < 0
        ? anchor.chapter * (scrollY - startY) / (pivot - startY)
        : anchor.chapter + (steps.length - anchor.chapter) * delta / Math.max(1, end - pivot);
    }
  }
  select(clampIndex(Math.floor(chapter)));
}
function measure() {
  // Reserve the tallest description even while the accordion is changing.
  if (innerWidth > 900) {
    const descriptions = steps.map(step => step.querySelector('p'));
    const titles = steps.reduce((total,step) => total + step.querySelector('h3').offsetHeight + 1, 0);
    const heights = descriptions.map(p => p.scrollHeight);
    const tallest = Math.max(...heights);
    descriptions.forEach((p,i) => p.style.setProperty('--expanded', heights[i] + 'px'));
    rail.style.minHeight = (titles + tallest + demo.offsetHeight + 42) + 'px';
  } else rail.style.minHeight = '';
  const room = innerHeight - 59;
  const pin = !calm && room >= 475 && stage.scrollHeight <= room + 2;
  family.classList.toggle('pinned',pin);
  startY = family.getBoundingClientRect().top + scrollY - 59;
  stride = pin ? (family.offsetHeight-stage.offsetHeight)/steps.length : 0;
  readScroll();
}
family.classList.add('ready');
select(0);
measure();
new ResizeObserver(measure).observe(stage);
addEventListener('load',measure);
addEventListener('resize',measure);
addEventListener('scroll',readScroll,{passive:true});
story.addEventListener('keydown',e => {
  if (!['ArrowLeft','ArrowRight'].includes(e.key)) return;
  e.preventDefault();
  go(selected+(e.key==='ArrowRight'?1:-1)*direction);
  (progress.contains(e.target)?dots:buttons)[selected].focus({preventScroll:true});
});
let drag;
function release() {
  drag = null;
  glass.classList.remove('moving');
  glass.style.removeProperty('--drag');
}
story.addEventListener('pointerdown', e => {
  if (!e.isPrimary || e.button !== 0 || e.target.closest('button,a')) return;
  drag = {x:e.clientX,y:e.clientY,id:e.pointerId};
  story.setPointerCapture(e.pointerId);
});
story.addEventListener('pointermove', e => {
  if (!drag || drag.id!==e.pointerId) return;
  const dx = e.clientX-drag.x;
  if (Math.abs(dx)<Math.abs(e.clientY-drag.y)) return;
  const outside = selected === (dx*direction>0?0:steps.length-1);
  if (!calm) {
    glass.classList.add('moving');
    glass.style.setProperty('--drag', Math.sign(dx)*Math.min(Math.abs(dx),glass.clientWidth)*(outside ? .16 : 1)+'px');
  }
});
story.addEventListener('pointerup', e => {
  if (!drag || drag.id!==e.pointerId) return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  release();
  if (Math.abs(dx)>Math.max(36,Math.abs(dy)*1.3)) go(selected-Math.sign(dx)*direction);
});
story.addEventListener('lostpointercapture',release);
story.addEventListener('pointercancel',release);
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
  }, {threshold:.55});
  observer.observe(value.closest('.big').parentElement);
}
document.querySelectorAll('[data-count]').forEach(prepareMetric);

// On phones, keep the reward for the selected child beside the task list.
function syncReward() {
  const active = live.querySelector('[data-tab][aria-pressed="true"]');
  cards.forEach((card, i) => card.classList.toggle('active-child', i === Number(active?.dataset.tab ?? 1)));
}
live.addEventListener('click', syncReward);
syncReward();

// Retain native controls until the custom button is available.
const film = document.querySelector('.film');
const clip = film.querySelector('video');
const labels = film.dataset.labels.split(',');
const playback = document.createElement('button');
playback.type = 'button';
const symbols = [
  '<path fill="currentColor" d="M7 4v16l13-8z"/>',
  '<path fill="currentColor" d="M6 4h4v16H6zm8 0h4v16h-4z"/>',
  '<path d="M3 4v6h6M3.3 10a9 9 0 1 1 1.1 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
];
function showPlayback() {
  const state = clip.ended ? 2 : clip.paused ? 0 : 1;
  playback.setAttribute('aria-label', labels[state]);
  playback.innerHTML = '<svg aria-hidden="true" viewBox="0 0 24 24">' + symbols[state] + '</svg>';
}
function togglePlayback() {
  if (clip.paused || clip.ended) clip.play().catch(showPlayback);
  else clip.pause();
}
film.append(playback);
clip.controls = false;
showPlayback();
for (const event of ['play','pause','ended']) clip.addEventListener(event, showPlayback);
playback.onclick = clip.onclick = togglePlayback;
if (!calm) {
  const once = new IntersectionObserver(([entry]) => {
    if (entry.intersectionRatio < .55) return;
    once.disconnect();
    if (!clip.currentTime && clip.paused) clip.play().catch(showPlayback);
  }, {threshold:.55});
  once.observe(clip);
}
