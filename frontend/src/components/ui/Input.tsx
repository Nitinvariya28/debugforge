import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

const baseInputCls =
  "w-full rounded-sm border border-borderDefault bg-codeBg px-3 text-sm text-txt-primary placeholder:text-txt-muted transition-colors focus:border-accent";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, error, className = "", id, ...rest },
  ref
) {
  const inputId = id || rest.name;
  return (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-[13px] font-medium text-txt-secondary">
          {label}
        </label>
      )}
      <input ref={ref} id={inputId} className={`${baseInputCls} h-[38px] ${className}`} {...rest} />
      {error && <p className="text-xs text-sev-critical">{error}</p>}
    </div>
  );
});

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  error?: string;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { label, error, className = "", id, ...rest },
  ref
) {
  const inputId = id || rest.name;
  return (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-[13px] font-medium text-txt-secondary">
          {label}
        </label>
      )}
      <textarea
        ref={ref}
        id={inputId}
        className={`${baseInputCls} min-h-[84px] py-2.5 leading-relaxed ${className}`}
        {...rest}
      />
      {error && <p className="text-xs text-sev-critical">{error}</p>}
    </div>
  );
});

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(function Select(
  { label, error, className = "", id, children, ...rest },
  ref
) {
  const inputId = id || rest.name;
  return (
    <div className="space-y-1.5">
      {label && (
        <label htmlFor={inputId} className="block text-[13px] font-medium text-txt-secondary">
          {label}
        </label>
      )}
      <select ref={ref} id={inputId} className={`${baseInputCls} h-[38px] ${className}`} {...rest}>
        {children}
      </select>
      {error && <p className="text-xs text-sev-critical">{error}</p>}
    </div>
  );
});
