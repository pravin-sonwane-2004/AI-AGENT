import { FormEvent, useMemo, useState } from "react";
import {
  Bot,
  CalendarClock,
  Check,
  FileCheck2,
  LockKeyhole,
  RotateCcw,
  Send,
  Sparkles,
  Stethoscope,
} from "lucide-react";

import { queuedUserMessage, resetDraft, sendMessage } from "./features/crmSlice";
import type { InteractionDraft, ToolCall } from "./features/crmSlice";
import { useAppDispatch, useAppSelector } from "./hooks";

const display = (value: string | number | boolean | null | undefined) => {
  if (value === true) return "Yes";
  if (value === false) return "No";
  return value ? String(value) : "";
};

function TextField({
  label,
  value,
  wide = false,
}: {
  label: string;
  value: string | number | boolean | null | undefined;
  wide?: boolean;
}) {
  return (
    <label className={wide ? "field wide" : "field"}>
      <span>{label}</span>
      <input value={display(value)} readOnly tabIndex={-1} aria-readonly="true" />
    </label>
  );
}

function TextAreaField({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <label className="field wide">
      <span>{label}</span>
      <textarea value={value ?? ""} readOnly tabIndex={-1} aria-readonly="true" />
    </label>
  );
}

function ChipList({ items, empty }: { items: string[]; empty: string }) {
  if (!items.length) {
    return <span className="empty-chip">{empty}</span>;
  }

  return (
    <div className="chip-row">
      {items.map((item) => (
        <span className="chip" key={item}>
          {item}
        </span>
      ))}
    </div>
  );
}

function StatusBadge({ draft }: { draft: InteractionDraft }) {
  const label = draft.saved ? "Saved" : draft.outcome_status ?? "Draft";
  return (
    <span className={draft.saved ? "status-badge saved" : "status-badge"}>
      <Check size={14} />
      {label}
    </span>
  );
}

function ToolTimeline({ toolCalls }: { toolCalls: ToolCall[] }) {
  return (
    <aside className="tool-timeline">
      <div className="section-title">
        <Sparkles size={16} />
        Tool Activity
      </div>
      {toolCalls.length === 0 ? (
        <p className="quiet">No tool call yet.</p>
      ) : (
        toolCalls.map((tool) => (
          <div className="tool-event" key={`${tool.name}-${tool.action}-${tool.message}`}>
            <div>
              <strong>{tool.name.replaceAll("_", " ")}</strong>
              <span>{tool.action.replaceAll("_", " ")}</span>
            </div>
            <p>{tool.message}</p>
          </div>
        ))
      )}
    </aside>
  );
}

function InteractionForm({ draft, toolCalls }: { draft: InteractionDraft; toolCalls: ToolCall[] }) {
  const materialCount = draft.materials_shared.length + draft.samples_provided.length;

  return (
    <section className="form-pane" aria-label="Interaction details">
      <header className="pane-header">
        <div>
          <p className="eyebrow">HCP Module</p>
          <h1>Log Interaction</h1>
        </div>
        <div className="header-actions">
          <StatusBadge draft={draft} />
          <span className="lock-badge">
            <LockKeyhole size={14} />
            AI Controlled
          </span>
        </div>
      </header>

      <div className="summary-strip">
        <div>
          <span>Interaction ID</span>
          <strong>{draft.interaction_id ?? "Pending"}</strong>
        </div>
        <div>
          <span>Priority</span>
          <strong>{draft.priority ?? "Unset"}</strong>
        </div>
        <div>
          <span>Resources</span>
          <strong>{materialCount}</strong>
        </div>
      </div>

      <div className="locked-form">
        <TextField label="HCP Name" value={draft.hcp_name} />
        <TextField label="Date" value={draft.interaction_date} />
        <TextField label="Interaction Type" value={draft.interaction_type} />
        <TextField label="Product Discussed" value={draft.product_discussed} />
        <TextField label="Sentiment" value={draft.sentiment} />
        <TextField label="Status Marker" value={draft.outcome_status} />
        <TextAreaField label="Interaction Summary" value={draft.summary} />
        <TextAreaField label="Next Steps" value={draft.next_steps} />
        <TextField label="Follow-up Date" value={draft.follow_up_date} />
        <TextField label="Follow-up Type" value={draft.follow_up_type} />
        <TextField label="Follow-up Owner" value={draft.follow_up_owner} />
        <TextField label="Consent Confirmed" value={draft.consent_confirmed} />
      </div>

      <div className="resource-grid">
        <div>
          <div className="section-title">
            <FileCheck2 size={16} />
            Materials Shared
          </div>
          <ChipList items={draft.materials_shared} empty="None recorded" />
        </div>
        <div>
          <div className="section-title">
            <Stethoscope size={16} />
            Samples
          </div>
          <ChipList items={draft.samples_provided} empty="None recorded" />
        </div>
      </div>

      <ToolTimeline toolCalls={toolCalls} />
    </section>
  );
}

function ChatPanel() {
  const dispatch = useAppDispatch();
  const { messages, sessionId, status, error } = useAppSelector((state) => state.crm);
  const [text, setText] = useState("");

  const canSend = text.trim().length > 0 && status !== "loading";

  const examples = useMemo(
    () => [
      "Today I met with Dr. Smith and discussed product X efficiency. Sentiment was positive and I shared brochures.",
      "Sorry, the name was actually Dr. John and the sentiment was negative.",
      "Schedule a high-priority follow-up call next Friday with me as the owner.",
      "I also emailed the clinical study and provided two starter samples with consent confirmed.",
      "Save this interaction.",
    ],
    [],
  );

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const message = text.trim();
    if (!message) return;
    dispatch(queuedUserMessage(message));
    dispatch(sendMessage({ message, sessionId }));
    setText("");
  };

  return (
    <section className="chat-pane" aria-label="AI assistant">
      <header className="chat-header">
        <div className="assistant-mark">
          <Bot size={22} />
        </div>
        <div>
          <p className="eyebrow">LangGraph Assistant</p>
          <h2>AI Copilot</h2>
        </div>
        <button
          className="icon-button"
          type="button"
          title="Start a new draft"
          onClick={() => dispatch(resetDraft(sessionId))}
        >
          <RotateCcw size={18} />
        </button>
      </header>

      <div className="message-list">
        {messages.map((message) => (
          <article className={`message ${message.role}`} key={message.id}>
            <p>{message.content}</p>
            {message.toolCalls?.length ? (
              <div className="message-tools">
                {message.toolCalls.map((tool) => (
                  <span key={`${tool.name}-${tool.action}`}>{tool.name.replaceAll("_", " ")}</span>
                ))}
              </div>
            ) : null}
          </article>
        ))}
        {status === "loading" ? (
          <article className="message assistant loading">
            <p>Thinking through the CRM tools...</p>
          </article>
        ) : null}
      </div>

      <div className="prompt-bank">
        {examples.map((example) => (
          <button key={example} type="button" onClick={() => setText(example)}>
            {example}
          </button>
        ))}
      </div>

      {error ? <p className="error-text">{error}</p> : null}

      <form className="chat-input" onSubmit={submit}>
        <textarea
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Describe the visit, correction, materials, follow-up, or save request"
          rows={3}
        />
        <button className="send-button" type="submit" disabled={!canSend} title="Send prompt">
          <Send size={18} />
        </button>
      </form>
    </section>
  );
}

function App() {
  const { draft, toolCalls } = useAppSelector((state) => state.crm);

  return (
    <main className="app-shell">
      <InteractionForm draft={draft} toolCalls={toolCalls} />
      <ChatPanel />
      <div className="mobile-footer">
        <CalendarClock size={16} />
        {draft.updated_at ? `Updated ${draft.updated_at}` : "Awaiting first interaction"}
      </div>
    </main>
  );
}

export default App;

