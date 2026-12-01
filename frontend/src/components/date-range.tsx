import { Field } from "./ui/field";
import { Input } from "./ui/input";

interface DateRangeProps {
  from: string;
  to: string;
  onChange: (value: { from?: string; to?: string }) => void;
  fromLabel?: string;
  toLabel?: string;
  idPrefix: string;
}

export function DateRange({
  from,
  to,
  onChange,
  fromLabel = "From",
  toLabel = "To",
  idPrefix,
}: DateRangeProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label={fromLabel} htmlFor={`${idPrefix}-from`}>
        <Input
          id={`${idPrefix}-from`}
          type="date"
          value={from}
          max={to || undefined}
          onChange={(event) => onChange({ from: event.target.value })}
        />
      </Field>
      <Field label={toLabel} htmlFor={`${idPrefix}-to`}>
        <Input
          id={`${idPrefix}-to`}
          type="date"
          value={to}
          min={from || undefined}
          onChange={(event) => onChange({ to: event.target.value })}
        />
      </Field>
    </div>
  );
}
