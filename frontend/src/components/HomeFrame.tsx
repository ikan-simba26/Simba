/**
 * The first screen's frame (2026-11-18, "Forest and Bone"): a deep forest rail
 * down the left, holding the logo, where the person is, the helper's way in
 * ("For helpers: teach a task"), the settings and, at its foot, whether SIMBA
 * is connected. The screen itself sits on the bone canvas to its right.
 *
 * It replaces the top bar of 2026-11-17. The rail's parts are stacked, one to
 * a row, so nothing on it can reach anything else at any scaling; the screen
 * beside it keeps every pixel of its height.
 */

import type { ReactNode } from "react";

import { BOOKINGS, HOME } from "../copy";
import { usePresenceMode } from "../presenceMode";
import { useStore } from "../store";
import { BrandMark } from "./Brand";
import { StatusLine } from "./StatusLine";
import { GearIcon } from "./ui";

const RAIL_ROW = `flex min-h-11 w-full items-center gap-3 rounded-md px-3 text-left text-small
                  transition-colors short:min-h-10`;

function HomeIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M3 10.5 12 3l9 7.5V21h-6v-6H9v6H3z" />
    </svg>
  );
}

function TeachIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <circle cx="12" cy="12" r="9" />
      <path d="m10 8 6 4-6 4z" />
    </svg>
  );
}

function TicketIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M4 7h16v3a2 2 0 0 0 0 4v3H4v-3a2 2 0 0 0 0-4z" />
      <path d="M14 7v10" strokeDasharray="2 2" />
    </svg>
  );
}

export function HomeFrame({ children, current = "home" }:
  { children: ReactNode; current?: "home" | "bookings" }) {
  const setTeachOpen = useStore((state) => state.setTeachOpen);
  const openWelcome = useStore((state) => state.openWelcome);
  const setBookingsOpen = useStore((state) => state.setBookingsOpen);
  const mode = usePresenceMode();
  const on = `${RAIL_ROW} bg-rail-hover font-semibold text-rail-ink`;
  const off = `${RAIL_ROW} text-rail-soft hover:bg-rail-hover hover:text-rail-ink`;

  return (
    <div className="flex h-full min-h-0 bg-canvas" data-testid="home-frame">
      <nav aria-label={HOME.railHome}
           className="simba-rail flex w-[248px] shrink-0 flex-col justify-between px-3.5 pt-6 pb-4
                      short:pt-4 short:pb-3"
           data-testid="home-bar">
        <div className="flex flex-col gap-7 short:gap-5">
          <div className="px-3">
            <BrandMark onRail />
          </div>
          <div className="flex flex-col gap-1">
            {current === "home" ? (
              <span aria-current="page" className={on}>
                <HomeIcon />
                {HOME.railHome}
              </span>
            ) : (
              <button type="button" className={off} onClick={() => setBookingsOpen(false)}
                      data-testid="rail-home">
                <HomeIcon />
                {HOME.railHome}
              </button>
            )}
            {current === "bookings" ? (
              <span aria-current="page" className={on}>
                <TicketIcon />
                {BOOKINGS.title}
              </span>
            ) : (
              <button type="button" className={off} onClick={() => setBookingsOpen(true)}
                      data-testid="rail-bookings">
                <TicketIcon />
                {BOOKINGS.title}
              </button>
            )}
          </div>
        </div>
        <div className="flex flex-col gap-1">
          <button type="button" onClick={() => setTeachOpen(true)} data-testid="teach-a-task"
                  className={off}>
            <TeachIcon />
            <span className="min-w-0">{HOME.forHelpers}</span>
          </button>
          <button type="button" onClick={openWelcome} data-testid="change-settings"
                  className={off}>
            <GearIcon />
            <span className="min-w-0">{HOME.settings}</span>
          </button>
          <div className="mt-3 border-t border-white/10 pt-3">
            <StatusLine activity={mode} inline onRail />
          </div>
        </div>
      </nav>
      <div className="simba-canvas flex min-h-0 min-w-0 flex-1 gap-7 px-10 pt-9 pb-6
                      short:gap-4 short:px-6 short:pt-5 short:pb-3">
        {children}
      </div>
    </div>
  );
}
