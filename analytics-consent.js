(() => {
  const copy = {
    en: ['Optional analytics', 'With your permission, Cloudflare Web Analytics measures visits, pages, countries, referrals, devices, browsers and performance. You can change your choice anytime.', 'Accept analytics', 'Reject analytics', 'Analytics choices', 'Privacy details', 'privacy.html'],
    de: ['Optionale Analyse', 'Mit Ihrer Einwilligung erfasst Cloudflare Web Analytics Besuche, Seiten, Länder, Herkunftsseiten, Geräte, Browser und Leistung. Sie können Ihre Wahl jederzeit ändern.', 'Analyse akzeptieren', 'Analyse ablehnen', 'Analyse-Einstellungen', 'Datenschutzdetails', 'datenschutz.html'],
    fr: ['Statistiques facultatives', 'Avec votre accord, Cloudflare Web Analytics mesure les visites, les pages, les pays, les sites référents, les appareils, les navigateurs et les performances. Vous pouvez changer votre choix à tout moment.', 'Accepter', 'Refuser', 'Choix des statistiques', 'Confidentialité', 'privacy-fr.html'],
    es: ['Análisis opcional', 'Con su consentimiento, Cloudflare Web Analytics mide visitas, páginas, países, sitios de referencia, dispositivos, navegadores y rendimiento. Puede cambiar su elección en cualquier momento.', 'Aceptar', 'Rechazar', 'Opciones de análisis', 'Privacidad', 'privacy-es.html'],
    ar: ['إحصاءات اختيارية', 'بموافقتك، تقيس Cloudflare Web Analytics الزيارات والصفحات والبلدان ومصادر الزيارات والأجهزة والمتصفحات والأداء. يمكنك تغيير اختيارك في أي وقت.', 'قبول الإحصاءات', 'رفض الإحصاءات', 'خيارات الإحصاءات', 'تفاصيل الخصوصية', 'privacy-ar.html']
  }[document.documentElement.lang] || null;
  if (!copy) return;
  const key = 'yusri-analytics-consent-v1';
  const get = () => { try { return localStorage.getItem(key); } catch { return null; } };
  const set = value => { try { localStorage.setItem(key, value); } catch {} };
  const load = () => {
    if (document.querySelector('script[data-cf-beacon]')) return;
    const script = document.createElement('script');
    script.type = 'module';
    script.src = 'https://static.cloudflareinsights.com/beacon.min.js';
    script.dataset.cfBeacon = JSON.stringify({token: '02db55cd7a2440f985c0ad071787c5eb'});
    document.body.append(script);
  };
  if (get() === 'yes') load();
  const manage = document.createElement('button');
  manage.type = 'button';
  manage.className = 'analytics-manage';
  manage.textContent = copy[4];
  const panel = document.createElement('section');
  panel.className = 'analytics-consent';
  panel.setAttribute('aria-label', copy[0]);
  panel.innerHTML = '<strong></strong><p></p><a class="analytics-privacy"></a><div class="analytics-actions"><button type="button" data-choice="no"></button><button type="button" data-choice="yes"></button></div>';
  panel.querySelector('strong').textContent = copy[0];
  panel.querySelector('p').textContent = copy[1];
  panel.querySelector('.analytics-privacy').textContent = copy[5];
  panel.querySelector('.analytics-privacy').href = copy[6];
  panel.querySelector('[data-choice="yes"]').textContent = copy[2];
  panel.querySelector('[data-choice="no"]').textContent = copy[3];
  const show = () => { panel.hidden = false; manage.hidden = true; };
  const hide = () => { panel.hidden = true; manage.hidden = false; };
  manage.addEventListener('click', show);
  panel.addEventListener('click', event => {
    const choice = event.target.closest('[data-choice]')?.dataset.choice;
    if (!choice) return;
    const previous = get();
    set(choice);
    hide();
    if (choice === 'yes') {
      if (get() === 'yes') location.reload();
      else load();
    } else if (previous === 'yes') location.reload();
  });
  document.body.append(manage, panel);
  if (get()) hide(); else show();
})();
