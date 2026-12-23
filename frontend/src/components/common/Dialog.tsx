import React, { useLayoutEffect, useRef } from "react";
import "../auth/auth.css";

interface ModalProps {
  onClose: () => void;
  /** Changes when the dialog shows another form: the new form's first field takes the focus. */
  step?: string;
  className: string;
  /** What names it to a screen reader: the id of its heading, or the name itself. */
  labelledBy?: string;
  label?: string;
  children: React.ReactNode;
}

/** Something over the page that blocks it. The browser's own <dialog> keeps the Tab key inside, closes on Escape and gives the focus back to the
 * button that opened it. Render it only while it is open. The focus goes to [data-autofocus], else to the first field. */
export const Modal: React.FC<ModalProps> = ({ onClose, step, className, labelledBy, label, children }) => {
  const ref = useRef<HTMLDialogElement>(null);
  const pressedOutside = useRef(false); // selecting text in a field and letting go outside the card is a click on the page behind it too

  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    // closed before it leaves the page: a dialog that is just removed does not give the focus back
    return () => dialog.close();
  }, []);

  useLayoutEffect(() => {
    ref.current?.querySelector<HTMLElement>("[data-autofocus], input, select, textarea")?.focus();
  }, [step]);

  return (
    <dialog
      ref={ref}
      className={className}
      aria-labelledby={labelledBy}
      aria-label={label}
      onPointerDown={(e) => (pressedOutside.current = e.target === e.currentTarget)}
      onClick={(e) => pressedOutside.current && e.target === e.currentTarget && onClose()}
      // React's development mode closes and reopens the dialog once: only a dialog that stays closed was closed by the visitor
      onClose={() => ref.current && !ref.current.open && onClose()}
    >
      {children}
    </dialog>
  );
};

/** The card in the middle of a dimmed page: sign-in, change password, document details. */
export const Dialog: React.FC<Omit<ModalProps, "className" | "label">> = ({ children, ...rest }) => (
  <Modal className="modal-backdrop" {...rest}>
    <div className="auth-card">{children}</div>
  </Modal>
);
