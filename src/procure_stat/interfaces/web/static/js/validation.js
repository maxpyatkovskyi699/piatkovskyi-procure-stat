// ProcureStat authentication form validation.

document.addEventListener("DOMContentLoaded", () => {
  const forms = document.querySelectorAll('form[data-validation="auth"]');

  const emailPattern =
    /^[A-Za-z0-9_%+-]+(?:\.[A-Za-z0-9_%+-]+)*@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$/;

  forms.forEach((form) => {
    const fields = Array.from(form.querySelectorAll("[data-validate]"));

    const passwordField = form.querySelector('[data-validate="password"]');

    function getErrorMessage(field) {
      const value = field.value.trim();
      const validationType = field.dataset.validate;

      if (field.required && !field.value) {
        return "This field is required.";
      }

      if (validationType === "email") {
        if (value.length > 254 || !emailPattern.test(value)) {
          return "Please enter a valid email address.";
        }
      }

      if (validationType === "password") {
        const length = Array.from(field.value).length;

        if (length < 8) {
          return "Password must contain at least 8 characters.";
        }

        if (length > 128) {
          return "Password must contain no more than 128 characters.";
        }
      }

      if (validationType === "confirm-password") {
        if (passwordField && field.value !== passwordField.value) {
          return "Passwords do not match.";
        }
      }

      return "";
    }

    function updateField(field, showError = true) {
      const errorElement = document.getElementById(`${field.id}-error`);

      if (!errorElement) {
        return true;
      }

      const message = showError ? getErrorMessage(field) : "";

      errorElement.textContent = message;
      errorElement.hidden = !message;

      field.classList.toggle("is-invalid", Boolean(message));
      field.setAttribute("aria-invalid", String(Boolean(message)));

      return !message;
    }

    function updatePasswordCounter(field) {
      const counter = form.querySelector(
        `[data-password-counter="${field.id}"]`,
      );

      if (!counter) {
        return;
      }

      const length = Array.from(field.value).length;
      const limit = 128;
      const isLimitReached = length >= limit;

      counter.textContent = isLimitReached
        ? `${length}/${limit} — Character limit reached`
        : `${length}/${limit}`;

      counter.classList.toggle("is-limit-reached", isLimitReached);

      counter.setAttribute(
        "aria-label",
        isLimitReached
          ? `Password character limit reached: ${limit} characters.`
          : `${length} of ${limit} password characters used.`,
      );
    }

    // Password visibility toggles.
    form.querySelectorAll("[data-password-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        const inputId = button.dataset.passwordToggle;
        const input = document.getElementById(inputId);

        if (!input) {
          return;
        }

        const isPassword = input.type === "password";

        input.type = isPassword ? "text" : "password";

        button.setAttribute(
          "aria-label",
          isPassword ? "Hide password" : "Show password",
        );

        button.setAttribute("aria-pressed", String(isPassword));

        button.classList.toggle("is-visible", isPassword);
      });
    });

    fields.forEach((field) => {
      field.dataset.touched = "false";

      if (field.dataset.validate === "password") {
        updatePasswordCounter(field);
      }

      field.addEventListener("blur", () => {
        field.dataset.touched = "true";
        updateField(field);
      });

      field.addEventListener("input", () => {
        if (field.dataset.validate === "password") {
          updatePasswordCounter(field);
        }

        if (field.dataset.touched === "true") {
          updateField(field);
        }

        if (field === passwordField) {
          const confirmField = form.querySelector(
            '[data-validate="confirm-password"]',
          );

          if (confirmField?.dataset.touched === "true") {
            updateField(confirmField);
          }
        }
      });
    });

    form.addEventListener("submit", (event) => {
      let isValid = true;
      let firstInvalidField = null;

      fields.forEach((field) => {
        field.dataset.touched = "true";

        const fieldIsValid = updateField(field);

        if (!fieldIsValid) {
          isValid = false;
          firstInvalidField ??= field;
        }
      });

      if (!isValid) {
        event.preventDefault();
        firstInvalidField?.focus();
      }
    });
  });
});
