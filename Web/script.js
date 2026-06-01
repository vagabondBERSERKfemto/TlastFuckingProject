$(document).ready(function() {
    $('#checkBtn').click(function() {
        let sender_name = $('#sender_name').val().trim();
        let sender_address = $('#sender_address').val().trim();
        let recipient_name = $('#recipient_name').val().trim();
        let recipient_address = $('#recipient_address').val().trim();
        let product_name = $('#product_name').val().trim();
        let weight = $('#weight').val().trim();

        if (!sender_name || !sender_address || !recipient_name || !recipient_address || !product_name || !weight || parseFloat(weight) <= 0) {
            $('#errorMsg').text('Пожалуйста, заполните все обязательные поля корректно.');
            return;
        }

        $('#errorMsg').text('');

        let notes = $('#notes').val().trim();

        let data = {
            sender_name, sender_address, recipient_name, recipient_address, product_name, weight, notes
        };

        // Сохраняем данные в sessionStorage для result.html
        sessionStorage.setItem('packageData', JSON.stringify(data));

        // Переход на страницу результата
        window.location.href = 'result.html';
    });
});
