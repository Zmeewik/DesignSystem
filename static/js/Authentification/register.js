document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = new FormData(e.target);

    const res = await fetch("/register", {
      method: "POST",
      body: form,
    });

    const data = await res.json();

    if (res.ok) {
      alert("Регистрация успешна");
      window.location.href = "/";
    } else {
      alert(data.message || "Ошибка регистрации");
    }
  });

  const passwordInput = document.getElementById("password");
  const submitBtn = document.getElementById("submit-btn");

  const rules = {
    length: document.getElementById("rule-length"),
    lower: document.getElementById("rule-lower"),
    upper: document.getElementById("rule-upper"),
    number: document.getElementById("rule-number"),
    symbol: document.getElementById("rule-symbol"),
  };

  document.getElementById("password").addEventListener("input", () => {
    const val = passwordInput.value;

    // Проверки
    const hasLength = val.length >= 8;
    const hasLower = /[a-z]/.test(val);
    const hasUpper = /[A-Z]/.test(val);
    const hasNumber = /\d/.test(val);
    const hasSymbol = /[!@#$%^&*()_+{}\[\]:;<>,.?~\\/-]/.test(val);

    // Обновляем UI
    rules.length.textContent = hasLength ? "" : "Минимум 8 символов";
    rules.lower.textContent = hasLower ? "" : "Минимум одна строчная буква";
    rules.upper.textContent = hasUpper ? "" : "Минимум одна заглавная буква";
    rules.number.textContent = hasNumber ? "" : "Минимум одна цифра";
    rules.symbol.textContent = hasSymbol ? "" : "Минимум один спецсимвол";

    // Активируем кнопку только если все правила соблюдены
    submitBtn.disabled = !(
      hasLength &&
      hasLower &&
      hasUpper &&
      hasNumber &&
      hasSymbol
    );
  });
});
