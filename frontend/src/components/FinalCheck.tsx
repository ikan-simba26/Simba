/**
 * The final screen (2026-10-16): the one step before SIMBA books, pays,
 * registers or changes a record (CLAUDE.md, the final-step rule).
 *
 * It says in plain words exactly what will happen (the backend's sentence),
 * shows the key details — what, how much, when — as the page stated them a
 * moment ago (`step.final`), and has two buttons: do it, and don't. Neither
 * is the default: they are the same size, the same colour and the same
 * weight, nothing has focus when the screen arrives, and nothing moves on by
 * itself. Every detail shows at every level: folding a level away must never
 * hide what is about to be done.
 */

import type { StepPresented } from "@shared/schema";

import { FINAL_CHECK } from "../copy";
import { Button } from "./ui";
import { useFramed } from "./framed";
import { TopLine } from "./StepShell";

export function FinalCheck({ step, answered, onAction }: {
  step: StepPresented;
  answered: boolean;
  onAction: (actionId: string) => void;
}) {
  const details = step.final ?? [];
  // In the task frame (2026-11-17) the card on the right IS the final screen:
  // the same details, complete, in amber. They are still here for a screen
  // reader and as the list of record, but not drawn twice.
  const framed = useFramed();
  const checked = details.find((detail) => detail.label === FINAL_CHECK.checked);
  const missing = details.find((detail) => detail.label === FINAL_CHECK.notOnPage);
  return (
    <div className="flex flex-col gap-4 short:gap-3" data-testid="final-check">
      <TopLine step={step} stages full answered={answered} />
      <h1 className={`font-display font-normal leading-[1.25] tracking-[-0.01em] text-ink ${framed
        ? "text-heading short:text-title" : "text-title short:text-lead"}`}>
        {step.instruction}
      </h1>
      {/* Two columns, each detail one line, its name before it: four to a
          row wrapped "17 October 2026" and a passenger's full name onto two
          lines, and put the answers past a 606px window (2026-10-16). */}
      <dl className={framed ? "sr-only" : `grid grid-cols-2 gap-x-8 gap-y-2 rounded-lg bg-tint px-6
                     py-4 short:gap-y-1 short:py-3`} data-testid="final-details">
        {details.map((detail) => (
          <div key={detail.label} className="flex min-w-0 items-baseline gap-3">
            <dt className="w-28 shrink-0 text-caption text-soft short:w-24">{detail.label}</dt>
            <dd className="min-w-0 text-body font-semibold text-ink tabular-nums short:text-small">
              {detail.value}
            </dd>
          </div>
        ))}
      </dl>
      {step.detail && <p className={`text-soft ${framed ? "text-lead short:text-body" : "text-body"}`}
                       data-testid="final-waits">{step.detail}</p>}
      {/* What SIMBA checked on the site's own page, drawn even beside the card
          (2026-11-22): a choice the page does not state is the one thing on
          this screen the person most needs to see before deciding. */}
      {checked && (
        <p className="text-body text-soft" data-testid="final-checked">
          <span aria-hidden="true">✓ </span>{checked.label}: {checked.value}
        </p>
      )}
      {missing && (
        <div role="alert" data-testid="final-not-on-page"
             className="rounded-lg border-2 border-turn bg-turn-tint px-5 py-3 text-body text-turn-ink">
          <strong className="font-semibold">{missing.label}.</strong> {missing.value}
        </div>
      )}
      {/* Two answers of equal weight, side by side: no default. */}
      <div className="flex flex-row gap-3" data-testid="final-answers">
        {step.actions.map((action) => (
          <Button key={action.id} variant="secondary" size="md" className="flex-1"
                  disabled={answered} onClick={() => onAction(action.id)}>
            {action.label}
          </Button>
        ))}
      </div>
    </div>
  );
}
