const menu = document.querySelector('.menu');
const sections = document.querySelector('#sections');
function setMenu(open) {
  sections.classList.toggle('open', open);
  menu.setAttribute('aria-expanded', String(open));
}
document.addEventListener('click', event => setMenu(menu.contains(event.target) && !sections.classList.contains('open')));
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && sections.classList.contains('open')) {
    setMenu(false);
    menu.focus();
  }
});
const filters = document.querySelectorAll('.filters button');
const panels = document.querySelectorAll('.panels article');
function selectFeature(index) {
  filters.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  panels.forEach((panel, i) => panel.hidden = i !== index);
}
filters.forEach((button, i) => button.onclick = () => selectFeature(i));
selectFeature(0);

const viewer = document.querySelector('dialog');
document.querySelectorAll('.preview').forEach(button => button.onclick = () => {
  const image = viewer.querySelector('img');
  const source = button.querySelector('img');
  image.alt = source.alt;
  image.src = source.currentSrc;
  viewer.classList.toggle("wide", source.naturalWidth > source.naturalHeight);
  viewer.showModal();
});
viewer.querySelector('button').onclick = () => viewer.close();
viewer.onclick = event => { if (event.target === viewer) viewer.close(); };
