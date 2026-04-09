"use client";

import { useMemo, useState, type ReactNode } from "react";
import {
  type CollisionDetection,
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  pointerWithin,
  useSensor,
  useSensors,
  closestCorners,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import { KanbanColumn } from "@/components/KanbanColumn";
import { KanbanCardPreview } from "@/components/KanbanCardPreview";
import { type BoardData } from "@/lib/kanban";

type KanbanBoardProps = {
  board: BoardData;
  boardError?: string;
  currentUser?: string;
  isLoadingBoard?: boolean;
  isLoggingOut?: boolean;
  isSyncingBoard?: boolean;
  onAddCard: (columnId: string, title: string, details: string) => Promise<void> | void;
  onDeleteCard: (columnId: string, cardId: string) => Promise<void> | void;
  onEditCard?: (cardId: string, title: string, details: string) => Promise<void> | void;
  onLogout?: () => void;
  onMoveCard: (activeId: string, overId: string) => Promise<void> | void;
  onRenameColumn: (columnId: string, title: string) => Promise<void> | void;
  onRetryLoad?: () => Promise<void> | void;
  sidebar?: ReactNode;
};

export const KanbanBoard = ({
  board,
  boardError = "",
  currentUser,
  isLoadingBoard = false,
  isLoggingOut = false,
  isSyncingBoard = false,
  onAddCard,
  onDeleteCard,
  onEditCard = async () => {},
  onLogout,
  onMoveCard,
  onRenameColumn,
  onRetryLoad,
  sidebar,
}: KanbanBoardProps) => {
  const [activeCardId, setActiveCardId] = useState<string | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  const collisionDetection: CollisionDetection = (args) => {
    const pointerHits = pointerWithin(args);
    if (pointerHits.length > 0) {
      return pointerHits;
    }
    return closestCorners(args);
  };

  const cardsById = useMemo(() => board.cards, [board.cards]);

  const handleDragStart = (event: DragStartEvent) => {
    setActiveCardId(event.active.id as string);
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveCardId(null);

    if (!over || active.id === over.id) {
      return;
    }

    void onMoveCard(active.id as string, over.id as string);
  };

  const activeCard = activeCardId ? cardsById[activeCardId] : null;

  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(32,157,215,0.25)_0%,_rgba(32,157,215,0.05)_55%,_transparent_70%)]" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(117,57,145,0.18)_0%,_rgba(117,57,145,0.05)_55%,_transparent_75%)]" />

      <main className="relative mx-auto flex min-h-screen max-w-[1500px] flex-col gap-10 px-6 pb-16 pt-12">
        <header className="flex flex-col gap-6 rounded-[32px] border border-[var(--stroke)] bg-white/80 p-8 shadow-[var(--shadow)] backdrop-blur">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--gray-text)]">
                Single Board Kanban
              </p>
              <h1 className="mt-3 font-display text-4xl font-semibold text-[var(--navy-dark)]">
                Kanban Studio
              </h1>
              <p className="mt-3 max-w-xl text-sm leading-6 text-[var(--gray-text)]">
                Keep momentum visible. Rename columns, drag cards between stages,
                and capture quick notes without getting buried in settings.
              </p>
            </div>
            <div className="rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-5 py-4">
              {onLogout ? (
                <>
                  <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
                    Signed in
                  </p>
                  <p className="mt-2 text-lg font-semibold text-[var(--primary-blue)]">
                    {currentUser ?? "user"}
                  </p>
                  <button
                    className="mt-4 rounded-full border border-[var(--stroke)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.18em] text-[var(--navy-dark)] transition hover:border-[var(--primary-blue)] hover:text-[var(--primary-blue)] disabled:cursor-not-allowed disabled:opacity-70"
                    disabled={isLoadingBoard || isLoggingOut || isSyncingBoard}
                    onClick={onLogout}
                    type="button"
                  >
                    {isLoggingOut ? "Logging out..." : "Log out"}
                  </button>
                </>
              ) : (
                <>
                  <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--gray-text)]">
                    Focus
                  </p>
                  <p className="mt-2 text-lg font-semibold text-[var(--primary-blue)]">
                    One board. {board.columns.length} columns. Local-first workflow.
                  </p>
                </>
              )}
            </div>
          </div>
          {isLoadingBoard ? (
            <div className="rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-4 py-3 text-sm text-[var(--gray-text)]">
              Loading the latest board from the backend...
            </div>
          ) : null}
          {!isLoadingBoard && isSyncingBoard ? (
            <div className="rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-4 py-3 text-sm text-[var(--gray-text)]">
              Saving board changes...
            </div>
          ) : null}
          {boardError ? (
            <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-[rgba(117,57,145,0.18)] bg-[rgba(117,57,145,0.08)] px-4 py-3 text-sm text-[var(--secondary-purple)]">
              <span>{boardError}</span>
              {onRetryLoad ? (
                <button
                  className="rounded-full border border-[rgba(117,57,145,0.18)] px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] transition hover:border-[var(--secondary-purple)]"
                  onClick={() => void onRetryLoad()}
                  type="button"
                >
                  Retry
                </button>
              ) : null}
            </div>
          ) : null}
          <div className="flex flex-wrap items-center gap-4">
            {board.columns.map((column) => (
              <div
                key={column.id}
                className="flex items-center gap-2 rounded-full border border-[var(--stroke)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy-dark)]"
              >
                <span className="h-2 w-2 rounded-full bg-[var(--accent-yellow)]" />
                {column.title}
              </div>
            ))}
          </div>
        </header>

        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_380px] xl:items-start">
          <DndContext
            sensors={sensors}
            collisionDetection={collisionDetection}
            onDragStart={handleDragStart}
            onDragEnd={handleDragEnd}
          >
            <section className="grid gap-6 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
              {board.columns.map((column) => (
                <KanbanColumn
                  key={column.id}
                  column={column}
                  cards={column.cardIds.map((cardId) => board.cards[cardId])}
                  onAddCard={onAddCard}
                  onDeleteCard={onDeleteCard}
                  onEditCard={onEditCard}
                  onRename={onRenameColumn}
                />
              ))}
            </section>
            <DragOverlay>
              {activeCard ? (
                <div className="w-[260px]">
                  <KanbanCardPreview card={activeCard} />
                </div>
              ) : null}
            </DragOverlay>
          </DndContext>
          {sidebar ? <div className="xl:sticky xl:top-8">{sidebar}</div> : null}
        </div>
      </main>
    </div>
  );
};
