/**
 * The help-me step (2026-11-17): the person does one small thing on the real
 * page — tick a box, type a code the website sent, enter their card — and
 * nothing else of the page is shown.
 *
 * The overlay is the whole window and draws the sentence, a frame, and two
 * buttons. The frame is empty: the host puts the real website, zoomed and
 * scrollable, exactly over it (`[simba] host help …`, `frontend/electron/
 * main.ts`), so the person clicks and types on the page itself. SIMBA and the
 * AI never see what is typed there; the backend only notices when the part is
 * gone, filled or solved, and goes on by itself — or the person presses
 * "I've done it". Two minutes of nothing asks "Still there?".
 */

import { useLayoutEffect, useRef } from "react";

import type { HandOver } from "@shared/schema";

import { HELP } from "../copy";
import { useStore } from "../store";
import { Button } from "./ui";

/** How far the website is zoomed in the frame, by what is asked. */
const ZOOM: Record<string, number> = { captcha: 1.5, code: 1.5, card: 1.25, other: 1 };

export function HelpMe({ bar }: { bar: HandOver }) {
  const answer = useStore((state) => state.answerHandover);
  const finalDetails = useStore((state) => state.finalDetails);
  const hole = useRef<HTMLDivElement>(null);
  const kind = bar.kind ?? "other";
  // The amount, as the final screen the person agreed to stated it
  // (2026-11-19): shown beside the card boxes, never worked out here.
  // The total first, then the rest in order (2026-11-28, live Readings: "Price
  // Rs.1721" was shown as what is paid; the page's total was Rs.1871).
  const amount = kind === "card"
    ? [/\b(total|to pay|amount payable|grand total)\b/i, /\b(amount|fare|price)\b/i]
        .map((said) => finalDetails?.find((detail) => said.test(detail.label))?.value)
        .find(Boolean)
    : undefined;

  // Tell the host where the frame is, now and whenever the window changes.
  useLayoutEffect(() => {
    const tell = () => {
      const box = hole.current?.getBoundingClientRect();
      if (!box) return;
      console.log(`[simba] host help ${Math.round(box.x)} ${Math.round(box.y)} `
        + `${Math.round(box.width)} ${Math.round(box.height)} ${ZOOM[kind] ?? 1}`);
    };
    tell();
    window.addEventListener("resize", tell);
    const watch = new ResizeObserver(tell);
    if (hole.current) watch.observe(hole.current);
    return () => {
      window.removeEventListener("resize", tell);
      watch.disconnect();
    };
  }, [kind, bar.idle]);

  return (
    // The spotlight (2026-11-17): the real page's one part lit on a dark ground,
    // under a bar in the spotlight colour.
    <div className="flex h-full w-full flex-col items-center gap-4 bg-spot-ground px-8 pt-6 pb-6
                    text-white short:gap-2 short:pt-3 short:pb-3" data-testid="help-me" data-kind={kind}>
      <div className="flex w-full max-w-[1100px] flex-col gap-1" aria-live="polite">
        <h1 className="text-title font-display font-normal leading-[1.2] tracking-[-0.01em] text-white
                       short:text-lead" data-testid="handover-sentence">
          {bar.idle ? HELP.stillThere : bar.sentence}
        </h1>
        <p className="text-small text-white/80">
          {bar.idle ? HELP.stillThereDetail : HELP.never(bar.site)}
        </p>
      </div>
      {/* The frame: empty. The real page is laid over it by the host. On a
          card step, what is being paid sits beside it (2026-11-19). */}
      <div className="flex min-h-0 w-full max-w-[1100px] flex-1 gap-6">
        <div ref={hole} data-testid="help-hole"
             className="simba-spot-ring min-h-0 min-w-0 flex-1 rounded-xl bg-surface" />
        {kind === "card" && (
          <aside className="flex w-[280px] shrink-0 flex-col gap-4 self-start rounded-xl bg-rail-hover p-6
                            short:gap-2 short:p-4" data-testid="help-paying">
            {amount && (
              <div className="flex flex-col gap-1">
                <span className="text-caption font-semibold text-rail-mint">{HELP.paying}</span>
                <span className="text-display font-semibold leading-none tracking-[-0.01em] text-white tabular-nums
                                 short:text-heading" data-testid="help-amount">{amount}</span>
                <span className="text-small text-rail-soft">{HELP.payingTo(bar.site)}</span>
              </div>
            )}
            <p className="text-small text-rail-soft">{HELP.cardNever}</p>
          </aside>
        )}
      </div>
      <div className="flex w-full max-w-[1100px] items-center gap-4">
        {bar.idle ? (
          <>
            <Button size="md" wide={false} variant="onDark" data-testid="handover-again"
                    onClick={() => answer("again")}>
              {HELP.again}
            </Button>
            <Button size="md" wide={false} variant="onDarkQuiet" data-testid="handover-stop"
                    onClick={() => answer("cancel")}>
              {HELP.stop}
            </Button>
          </>
        ) : (
          <>
            <Button size="md" wide={false} variant="onDark" data-testid="handover-done"
                    onClick={() => answer("done")}>
              {HELP.done}
            </Button>
            <Button size="md" wide={false} variant="onDarkQuiet" data-testid="handover-stop"
                    onClick={() => answer("cancel")}>
              {HELP.stop}
            </Button>
          </>
        )}
      </div>
    </div>
  );
}
