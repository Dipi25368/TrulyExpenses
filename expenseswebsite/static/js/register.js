const registrationForm = document.querySelector("#registrationForm");

if (registrationForm) {
  const emailField = registrationForm.querySelector('[name="email"]');
  const usernameField = registrationForm.querySelector('[name="username"]');
  const passwordField = registrationForm.querySelector('[name="password"]');
  const passwordToggle = registrationForm.querySelector(".showPasswordToggle");
  const passwordStrengthBar = registrationForm.querySelector(".passwordStrengthBar");
  const passwordStrengthText = registrationForm.querySelector(".passwordStrengthText");
  const submitButton = registrationForm.querySelector(".submit-btn");
  const csrfToken = registrationForm.querySelector('[name="csrfmiddlewaretoken"]').value;
  const checks = {
    email: { pending: false, invalid: false, sequence: 0 },
    username: { pending: false, invalid: false, sequence: 0 },
  };

  const updateSubmitState = () => {
    submitButton.disabled = Object.values(checks).some(
      (check) => check.pending || check.invalid,
    );
  };

  const setFeedback = (field, invalid, message) => {
    const feedback = registrationForm.querySelector(`.${field}FeedbackArea`);
    const input = field === "email" ? emailField : usernameField;
    input.classList.toggle("is-invalid", invalid);
    feedback.textContent = message;
    feedback.style.display = message ? "block" : "none";
  };

  const validateAvailability = (field, input, endpoint) => {
    const value = input.value.trim();
    const state = checks[field];
    const sequence = ++state.sequence;

    if (!value) {
      state.pending = false;
      state.invalid = false;
      setFeedback(field, false, "");
      updateSubmitState();
      return;
    }

    state.pending = true;
    state.invalid = false;
    setFeedback(field, false, "Checking...");
    updateSubmitState();

    fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify({ [field]: value }),
    })
      .then(async (response) => {
        const data = await response.json();
        if (sequence !== state.sequence) return;
        const error = data[`${field}_error`];
        state.invalid = Boolean(error);
        state.pending = false;
        setFeedback(field, state.invalid, error || "");
        updateSubmitState();
      })
      .catch(() => {
        if (sequence !== state.sequence) return;
        state.invalid = true;
        state.pending = false;
        setFeedback(field, true, "Unable to validate this field right now.");
        updateSubmitState();
      });
  };

  let emailTimer;
  let usernameTimer;
  emailField.addEventListener("input", () => {
    checks.email.sequence += 1;
    checks.email.pending = false;
    checks.email.invalid = false;
    setFeedback("email", false, "");
    updateSubmitState();
    window.clearTimeout(emailTimer);
    emailTimer = window.setTimeout(
      () => validateAvailability("email", emailField, "/authentication/validate-email/"),
      300,
    );
  });
  usernameField.addEventListener("input", () => {
    checks.username.sequence += 1;
    checks.username.pending = false;
    checks.username.invalid = false;
    setFeedback("username", false, "");
    updateSubmitState();
    window.clearTimeout(usernameTimer);
    usernameTimer = window.setTimeout(
      () => validateAvailability("username", usernameField, "/authentication/validate-username/"),
      300,
    );
  });

  passwordToggle.addEventListener("click", () => {
    const visible = passwordField.type === "password";
    passwordField.type = visible ? "text" : "password";
    passwordToggle.textContent = visible ? "Hide" : "Show";
  });

  passwordField.addEventListener("input", () => {
    const value = passwordField.value;
    let score = 0;
    if (value.length >= 8) score += 1;
    if (/[A-Z]/.test(value) && /[a-z]/.test(value)) score += 1;
    if (/\d/.test(value)) score += 1;
    if (/[^A-Za-z0-9]/.test(value)) score += 1;
    const labels = ["Enter a password", "Weak", "Fair", "Good", "Strong"];
    passwordStrengthBar.style.width = `${score * 25}%`;
    passwordStrengthBar.className = `progress-bar passwordStrengthBar ${
      score < 2 ? "bg-danger" : score < 4 ? "bg-warning" : "bg-success"
    }`;
    passwordStrengthText.textContent = labels[score];
  });
}
