/* Enquiry form: check the fields, send them as JSON to the form's own path,
   and say "Thank you" only once the server confirms the entry was saved (201).
   On any failure the visitor keeps everything they typed. */
const SEND_TIMEOUT_MS = 15000;

const form = document.querySelector('.enquiry-form');
const submitBtn = form.querySelector('[type="submit"]');
const notice = form.querySelector('.form-notice');
const thankYou = document.querySelector('#thank-you');
const fields = [...form.querySelectorAll('[data-field]')];

const controls = (field) => [...field.querySelectorAll('input, select, textarea')];

const errorFor = (field) => {
  const inputs = controls(field);
  const first = inputs[0];
  if (first.type === 'checkbox') {
    const missing = 'required' in field.dataset && !inputs.some((i) => i.checked);
    return missing ? field.dataset.required : '';
  }
  if (first.required && !first.value.trim()) return 'This question is required.';
  if (first.validity.typeMismatch) return 'Enter a valid email address.';
  return '';
};

const showError = (field, message) => {
  field.querySelector('.field-error').textContent = message;
  const target = field.matches('fieldset') ? field : controls(field)[0];
  if (message) target.setAttribute('aria-invalid', 'true');
  else target.removeAttribute('aria-invalid');
};

const clearErrors = () => {
  fields.forEach((field) => showError(field, ''));
  notice.hidden = true;
};

const readForm = () => {
  const data = {};
  fields.forEach((field) => {
    const inputs = controls(field);
    const { name, type } = inputs[0];
    if (field.dataset.field === 'list') data[name] = inputs.filter((i) => i.checked).map((i) => i.value);
    else if (type === 'checkbox') data[name] = inputs[0].checked;
    else if (type === 'radio') data[name] = inputs.find((i) => i.checked)?.value ?? null;
    else data[name] = inputs[0].value.trim() || null;
  });
  return data;
};

// Once a field has an error, recheck it as the visitor corrects it.
fields.forEach((field) => {
  field.addEventListener('input', () => {
    if (field.querySelector('.field-error').textContent) showError(field, errorFor(field));
  });
});

form.addEventListener('reset', clearErrors);

form.querySelectorAll('[data-clear]').forEach((button) => {
  button.addEventListener('click', () => {
    form.querySelectorAll(`[name="${button.dataset.clear}"]`).forEach((i) => { i.checked = false; });
  });
});

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  if (submitBtn.disabled) return;
  clearErrors();

  const invalid = fields.filter((field) => {
    const message = errorFor(field);
    showError(field, message);
    return message;
  });
  if (invalid.length) {
    controls(invalid[0])[0].focus();
    return;
  }

  // AbortController rather than AbortSignal.timeout, which iOS 15 lacks.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), SEND_TIMEOUT_MS);
  submitBtn.disabled = true;
  try {
    const response = await fetch(form.action, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(readForm()),
      signal: controller.signal
    });
    if (response.status !== 201) throw new Error(`Unexpected status ${response.status}`);
    form.reset();
    form.hidden = true;
    thankYou.hidden = false;
    thankYou.focus();
  } catch (err) {
    notice.hidden = false;
    notice.focus();
  } finally {
    clearTimeout(timer);
    submitBtn.disabled = false;
  }
});
