(() => {
  const language = document.documentElement.lang;
  const [send, busy, ok, error, limited] = {
    en:['Send message','Sending…','Thank you. Your message was sent.','Unable to confirm delivery. Please email us directly.','Please wait a minute before trying again.'],
    de:['Nachricht senden','Wird gesendet…','Danke! Ihre Nachricht wurde gesendet.','Versand nicht bestätigt. Bitte schreiben Sie uns per E-Mail.','Bitte warten Sie eine Minute und versuchen Sie es erneut.'],
    ar:['إرسال الرسالة','جارٍ الإرسال…','شكرًا لك، أُرسلت رسالتك.','تعذّر تأكيد الإرسال. راسلنا بالبريد الإلكتروني.','انتظر دقيقة قبل المحاولة مجددًا.'],
    es:['Enviar mensaje','Enviando…','Gracias. Tu mensaje se ha enviado.','No se pudo confirmar el envío. Escríbenos por correo.','Espera un minuto antes de volver a intentarlo.'],
    fr:['Envoyer le message','Envoi en cours…','Merci, votre message a été envoyé.','Envoi non confirmé. Contactez-nous par e-mail.','Veuillez patienter une minute avant de réessayer.']
  }[language];
  const template = document.getElementById('contact-template');
  const form = template.content.querySelector('form');
  const button = form.querySelector('button');
  const status = form.querySelector('[role=status]');
  const challenge = document.createElement('div');
  challenge.style.marginBlock = '1rem';
  button.before(challenge);
  let token = '', widget, pending = false;
  const invalidate = () => { token = ''; button.disabled = true; };
  form.addEventListener('submit',async e => {
    e.preventDefault();
    if (pending || !token) return;
    const message = form.elements.message.value.trim();
    if (!message) {
      form.elements.message.value = '';
      form.reportValidity();
      return;
    }
    const payload = {message, email:form.elements.email.value.trim(),company:form.elements.company.value,token};
    pending = true;
    invalidate();
    button.textContent = busy;
    status.textContent = '';
    const controller = new AbortController();
    const timeout = setTimeout(()=>controller.abort(),25000);
    try {
      const response = await fetch('https://contact.alswied.de/yusri',{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),
        credentials:'omit',referrerPolicy:'no-referrer',signal:controller.signal,redirect:'error'
      });
      if (response.status === 429) status.textContent = limited;
      else if (response.ok && (await response.json()).ok === true) {
        form.reset();
        status.textContent = ok;
      } else status.textContent = error;
    } catch { status.textContent = error; }
    finally {
      clearTimeout(timeout);
      pending = false;
      button.textContent = send;
      window.turnstile.reset(widget);
    }
  });
  template.replaceWith(form);
  if (location.origin !== 'https://yusri.alswied.de') {
    status.textContent = 'Preview · yusri.alswied.de';
    return;
  }
  const script = document.createElement('script');
  script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
  script.onerror = () => {status.textContent = error;};
  script.onload = () => {
    window.turnstile.ready(()=>{
      widget = window.turnstile.render(challenge,{
        sitekey:'0x4AAAAAAG07jkkmTCmxrucN', action:'yusri_contact',language,size:'flexible',
        callback:value=>{token=value;button.disabled=pending;},
        'expired-callback':invalidate,
        'error-callback':()=>{invalidate();status.textContent=error;}
      });
    });
  };
  document.head.append(script);
})();
