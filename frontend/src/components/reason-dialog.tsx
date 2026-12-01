import { useEffect, useState } from "react";

import { Button } from "./ui/button";
import { Dialog, DialogContent } from "./ui/dialog";
import { Field } from "./ui/field";
import { Spinner } from "./ui/spinner";
import { Textarea } from "./ui/textarea";

interface ReasonDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  confirmLabel: string;
  required?: boolean;
  minLength?: number;
  tone?: "primary" | "danger";
  pending?: boolean;
  onConfirm: (reason: string) => void;
}

export function ReasonDialog({
  open,
  onOpenChange,
  title,
  description,
  confirmLabel,
  required = false,
  minLength = 0,
  tone = "primary",
  pending = false,
  onConfirm,
}: ReasonDialogProps) {
  const [reason, setReason] = useState("");
  const [touched, setTouched] = useState(false);

  useEffect(() => {
    if (!open) {
      setReason("");
      setTouched(false);
    }
  }, [open]);

  const trimmed = reason.trim();
  const tooShort = trimmed.length > 0 && trimmed.length < minLength;
  const missing = required && trimmed.length === 0;
  const invalid = tooShort || missing;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title={title} description={description}>
        <Field
          label={required ? "Reason" : "Reason (optional)"}
          htmlFor="reason"
          hint={
            minLength > 0
              ? `At least ${minLength} characters. This is stored in the booking history.`
              : "Stored in the booking history."
          }
          error={
            touched && missing
              ? "A reason is required."
              : touched && tooShort
                ? `Please use at least ${minLength} characters.`
                : undefined
          }
        >
          <Textarea
            id="reason"
            value={reason}
            maxLength={500}
            onChange={(event) => {
              setReason(event.target.value);
              setTouched(true);
            }}
            placeholder="Explain the decision…"
            aria-invalid={touched && invalid}
          />
        </Field>
        <div className="mt-6 flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={pending}>
            Keep as is
          </Button>
          <Button
            variant={tone === "danger" ? "danger" : "primary"}
            disabled={pending || (touched && invalid)}
            onClick={() => {
              setTouched(true);
              if (invalid) return;
              onConfirm(trimmed);
            }}
          >
            {pending ? <Spinner /> : null}
            {confirmLabel}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
