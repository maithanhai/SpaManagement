const paymentForm = document.getElementById("cashier-payment-form");

if (paymentForm) {
    const discountInput = document.getElementById("discount_percent");
    const discountError = document.getElementById("discount-error");
    const discountAmount = document.getElementById("discount-amount");
    const vatAmount = document.getElementById("vat-amount");
    const totalAmount = document.getElementById("total-amount");
    const confirmButton = document.getElementById("confirm-payment");
    const servicePrice = Number(paymentForm.dataset.servicePrice);
    const vatPercent = Number(paymentForm.dataset.vatPercent);
    const maxDiscount = Number(discountInput.max);

    function updatePaymentAmounts() {
        const discountPercent = discountInput.valueAsNumber;
        const valid = Number.isInteger(discountPercent)&&discountPercent>=0&&discountPercent<=maxDiscount;
        const message = valid ? "" : `Nhập % giảm giá từ 0 đến ${maxDiscount}%.`;

        discountInput.setCustomValidity(message);
        discountInput.classList.toggle("is-invalid", !valid);
        discountError.textContent = message;
        discountError.hidden = valid;
        confirmButton.disabled = !valid;

        if (!valid) {
            discountAmount.textContent = "---";
            vatAmount.textContent = "---";
            totalAmount.textContent = "---";
            return false;
        }

        const discount = servicePrice * discountPercent / 100;
        const taxableAmount = servicePrice - discount;
        const vat = taxableAmount * vatPercent / 100;
        const total = taxableAmount + vat;

        discountAmount.textContent = discount.toLocaleString("en")+ " VNĐ";
        vatAmount.textContent = vat.toLocaleString("en")+" VNĐ";
        totalAmount.textContent = total.toLocaleString("en")+ " VNĐ";
        return true;
    }

    discountInput.addEventListener("input", updatePaymentAmounts);
    paymentForm.addEventListener("submit", (event) => {
        if (!updatePaymentAmounts()) {
            event.preventDefault();
            discountInput.reportValidity();
        }
    });

    updatePaymentAmounts();
}
