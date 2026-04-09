import { useState, type FormEvent } from "react";
import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import clsx from "clsx";
import type { Card } from "@/lib/kanban";

type KanbanCardProps = {
  card: Card;
  onDelete: (cardId: string) => void;
  onEdit: (cardId: string, title: string, details: string) => void;
};

export const KanbanCard = ({ card, onDelete, onEdit }: KanbanCardProps) => {
  const {
    attributes,
    listeners,
    setNodeRef,
    setActivatorNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({ id: card.id });

  const [isEditing, setIsEditing] = useState(false);
  const [editTitle, setEditTitle] = useState(card.title);
  const [editDetails, setEditDetails] = useState(card.details);

  // Sync fields when the card is updated externally (e.g. by the AI assistant)
  // but only when the edit form is not open.
  if (!isEditing && card.title !== editTitle) setEditTitle(card.title);
  if (!isEditing && card.details !== editDetails) setEditDetails(card.details);

  const handleEditSave = (event: FormEvent) => {
    event.preventDefault();
    const trimmedTitle = editTitle.trim();
    if (!trimmedTitle) return;
    onEdit(card.id, trimmedTitle, editDetails.trim());
    setIsEditing(false);
  };

  const handleEditCancel = () => {
    setEditTitle(card.title);
    setEditDetails(card.details);
    setIsEditing(false);
  };

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  return (
    <article
      ref={setNodeRef}
      style={style}
      className={clsx(
        "group relative rounded-2xl border border-transparent bg-white px-4 py-4 shadow-[0_12px_24px_rgba(3,33,71,0.08)]",
        "transition-all duration-150",
        isDragging && "opacity-60 shadow-[0_18px_32px_rgba(3,33,71,0.16)]"
      )}
      data-testid={`card-${card.id}`}
    >
      {isEditing ? (
        <form onSubmit={handleEditSave} className="space-y-2">
          <input
            autoFocus
            value={editTitle}
            onChange={(e) => setEditTitle(e.target.value)}
            placeholder="Card title"
            className="w-full rounded-xl border border-[var(--stroke)] px-3 py-2 text-sm font-semibold text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
            required
          />
          <textarea
            value={editDetails}
            onChange={(e) => setEditDetails(e.target.value)}
            placeholder="Details"
            rows={3}
            className="w-full resize-none rounded-xl border border-[var(--stroke)] px-3 py-2 text-sm text-[var(--gray-text)] outline-none transition focus:border-[var(--primary-blue)]"
          />
          <div className="flex items-center gap-2">
            <button
              type="submit"
              disabled={!editTitle.trim()}
              className="rounded-full bg-[var(--primary-blue)] px-3 py-1 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
            >
              Save
            </button>
            <button
              type="button"
              onClick={handleEditCancel}
              className="rounded-full border border-[var(--stroke)] px-3 py-1 text-xs font-semibold uppercase tracking-wide text-[var(--gray-text)] transition hover:text-[var(--navy-dark)]"
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          {/* Drag handle — top-left, appears on hover */}
          <button
            ref={setActivatorNodeRef}
            {...listeners}
            {...attributes}
            type="button"
            aria-label={`Drag ${card.title}`}
            className="absolute left-2 top-1/2 -translate-y-1/2 cursor-grab rounded px-1 py-0.5 text-[var(--gray-text)] opacity-0 transition-opacity group-hover:opacity-100 focus:opacity-100 active:cursor-grabbing"
            tabIndex={0}
          >
            ⠿
          </button>

          {/* Card content — full width, left-padded to clear the drag handle on hover */}
          <div className="pl-5">
            <h4 className="font-display text-sm font-semibold leading-snug text-[var(--navy-dark)]">
              {card.title}
            </h4>
            {card.details && (
              <p className="mt-1.5 text-sm leading-relaxed text-[var(--gray-text)]">
                {card.details}
              </p>
            )}
          </div>

          {/* Action buttons — top-right, appear on hover, absolutely positioned so they don't push content */}
          <div className="absolute right-2 top-2 flex gap-1 opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100">
            <button
              type="button"
              onClick={() => setIsEditing(true)}
              className="rounded-full border border-[var(--stroke)] bg-white px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[var(--gray-text)] shadow-sm transition hover:text-[var(--navy-dark)]"
              aria-label={`Edit ${card.title}`}
            >
              Edit
            </button>
            <button
              type="button"
              onClick={() => onDelete(card.id)}
              className="rounded-full border border-[var(--stroke)] bg-white px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[var(--gray-text)] shadow-sm transition hover:text-[var(--navy-dark)]"
              aria-label={`Delete ${card.title}`}
            >
              Del
            </button>
          </div>
        </>
      )}
    </article>
  );
};
