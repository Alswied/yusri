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
function go(i) {
  const target = clampIndex(i);
  select(target);
  // Only the pinned section changes its page position. Never animate through
  // intervening chapters when selecting a distant one.
  if (stride) window.scrollTo({top:startY + stride * (target + .5), behavior:'instant'});
}
function readScroll() {
  if (stride) select(clampIndex(Math.floor((scrollY-startY)/stride)));
}
function measure() {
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
