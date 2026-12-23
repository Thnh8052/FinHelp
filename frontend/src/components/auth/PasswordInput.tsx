import React, { useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { useLanguage } from "../../context/LanguageContext";
import "./auth.css";

interface PasswordInputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "type"> {
  id: string;
}

/** Consistent password input with accessible show/hide toggle used across sign-in, sign-up, reset, and change-password forms. */
export const PasswordInput: React.FC<PasswordInputProps> = ({
  id,
  className = "auth-input",
  ...rest
}) => {
  const { t } = useLanguage();
  const [visible, setVisible] = useState(false);

  return (
    <div className="auth-password-wrap">
      <input
        id={id}
        type={visible ? "text" : "password"}
        className={className}
        {...rest}
      />
      <button
        type="button"
        className="auth-password-toggle"
        onClick={() => setVisible((v) => !v)}
        aria-pressed={visible}
        aria-label={visible ? t.auth.hidePassword : t.auth.showPassword}
        aria-controls={id}
      >
        {visible ? <EyeOff size={16} aria-hidden /> : <Eye size={16} aria-hidden />}
      </button>
    </div>
  );
};
