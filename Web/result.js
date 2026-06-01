$(document).ready(function() {
  // Получаем данные из sessionStorage
  let data = JSON.parse(sessionStorage.getItem('packageData'));

  if (!data) {
    alert('Данные не найдены. Вернитесь на предыдущую страницу.');
    window.location.href = 'index.html';
    return;
  }

  function escapeHtml(s) {
    return $('<div>').text(s).html();
  }

  // Генерация кода HTML как текст
  function generateHtmlCode(data) {
    return `
<div class="card">
  <h2>Почтовая посылка</h2>
  <p><strong>Отправитель:</strong> ${escapeHtml(data.sender_name)}<br>
  <strong>Адрес:</strong> ${escapeHtml(data.sender_address)}</p>
  <p><strong>Получатель:</strong> ${escapeHtml(data.recipient_name)}<br>
  <strong>Адрес:</strong> ${escapeHtml(data.recipient_address)}</p>
  <p><strong>Содержимое:</strong> ${escapeHtml(data.product_name)}<br>
  <strong>Вес (кг):</strong> ${escapeHtml(data.weight)}</p>
  ${data.notes ? `<p><strong>Примечание:</strong> ${escapeHtml(data.notes)}</p>` : ''}
</div>`;
  }

  // Генерация кода XML
  function generateXmlCode(data) {
    return `<?xml version="1.0" encoding="UTF-8"?>
<package>
  <sender>
    <name>${escapeHtml(data.sender_name)}</name>
    <address>${escapeHtml(data.sender_address)}</address>
  </sender>
  <recipient>
    <name>${escapeHtml(data.recipient_name)}</name>
    <address>${escapeHtml(data.recipient_address)}</address>
  </recipient>
  <content>
    <product>${escapeHtml(data.product_name)}</product>
    <weight unit="kg">${escapeHtml(data.weight)}</weight>
  </content>
  ${data.notes ? `<notes>${escapeHtml(data.notes)}</notes>` : ''}
  <created_at>${new Date().toISOString()}</created_at>
</package>`;
  }

  // Вставляем код в pre
  const htmlCode = generateHtmlCode(data);
  const xmlCode = generateXmlCode(data);

  $('#htmlPreview').text(htmlCode);
  $('#xmlPreview').text(xmlCode);

  // Кнопка скачать HTML
  $('#downloadHtmlBtn').click(function() {
    const blob = new Blob([htmlCode], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'package.html';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  });

  // Кнопка скачать XML
  $('#downloadXmlBtn').click(function() {
    const blob = new Blob([xmlCode], { type: 'application/xml' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'package.xml';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  });
});
