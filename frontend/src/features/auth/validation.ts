const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export interface LoginFormValues {
  email: string;
  password: string;
}

export interface RegisterFormValues {
  firstName: string;
  lastName: string;
  email: string;
  password: string;
  confirmPassword: string;
}

export function validateLoginForm(
  values: LoginFormValues
): Record<string, string> {
  const errors: Record<string, string> = {};
  const email = values.email.trim();

  if (!email) {
    errors.email = 'auth.errors.emailRequired';
  } else if (!EMAIL_PATTERN.test(email)) {
    errors.email = 'auth.errors.emailInvalid';
  }

  if (!values.password) {
    errors.password = 'auth.errors.passwordRequired';
  }

  return errors;
}

export function validateRegisterForm(
  values: RegisterFormValues
): Record<string, string> {
  const errors: Record<string, string> = {};
  const email = values.email.trim();

  if (!values.firstName.trim()) {
    errors.first_name = 'auth.errors.firstNameRequired';
  }

  if (!values.lastName.trim()) {
    errors.last_name = 'auth.errors.lastNameRequired';
  }

  if (!email) {
    errors.email = 'auth.errors.emailRequired';
  } else if (!EMAIL_PATTERN.test(email)) {
    errors.email = 'auth.errors.emailInvalid';
  }

  if (!values.password) {
    errors.password = 'auth.errors.passwordRequired';
  } else if (values.password.length < 8) {
    errors.password = 'auth.errors.passwordMinLength';
  }

  if (!values.confirmPassword) {
    errors.password_confirm = 'auth.errors.confirmPasswordRequired';
  } else if (values.password !== values.confirmPassword) {
    errors.password_confirm = 'auth.errors.passwordMismatch';
  }

  return errors;
}
