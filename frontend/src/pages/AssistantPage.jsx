import React, { useEffect, useRef, useState } from "react";
import AssistantComponent from "../components/assistant/AssistantComponents.jsx";
import MarkdownText from "../components/assistant/MarkdownText.jsx";
import { Banner, Button, Card, Page, Select, TextInput } from "../components/ui.jsx";
import { assistantApi } from "../services/stockwise.js";

const STORAGE_KEY = "stockwise_assistant_conversation";
const DEFAULT_SUGGESTIONS = [
  "What should I buy this week?",
  "Which ingredients may run out?",
  "Forecast tomato demand.",
  "Compare tomato and potato demand.",
  "Which ingredients expire soon?",
  "Check my inventory.",
];

function toMessage(item) {
  return {
    id: item.id ?? `${item.role}-${Math.random().toString(36).slice(2)}`,
    role: item.role,
    text: item.content ?? item.text ?? "",
    components: item.components || [],
    warnings: item.warnings || [],
    suggestions: item.suggestions || [],
    tools: item.tools || [],
  };
}

export default function AssistantPage() {
  const [draft, setDraft] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [messages, setMessages] = useState([]);
  const [suggestions, setSuggestions] = useState(DEFAULT_SUGGESTIONS);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const controllerRef = useRef(null);
  const transcriptRef = useRef(null);
  const [copiedId, setCopiedId] = useState(null);

  async function reloadConversations() {
    try {
      const data = await assistantApi.conversations();
      setConversations(data.conversations || []);
    } catch {
      // A conversation list failure must not hide the chat itself.
    }
  }

  async function loadConversation(id) {
    if (!id) return;
    setError("");
    try {
      const detail = await assistantApi.conversation(id);
      setConversationId(detail.id);
      localStorage.setItem(STORAGE_KEY, detail.id);
      setMessages((detail.messages || []).map(toMessage));
      setSuggestions(DEFAULT_SUGGESTIONS);
    } catch (requestError) {
      setError(requestError.message);
      localStorage.removeItem(STORAGE_KEY);
      setConversationId(null);
      setMessages([]);
    }
  }

  useEffect(() => {
    reloadConversations();
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) loadConversation(saved);
  }, []);

  useEffect(() => {
    const node = transcriptRef.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages, running]);

  function newChat() {
    controllerRef.current?.abort();
    setConversationId(null);
    setMessages([]);
    setError("");
    setSuggestions(DEFAULT_SUGGESTIONS);
    localStorage.removeItem(STORAGE_KEY);
  }

  async function removeConversation() {
    if (!conversationId) return;
    if (!window.confirm("Delete this conversation?")) return;
    try {
      await assistantApi.removeConversation(conversationId);
      newChat();
      await reloadConversations();
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function send(text) {
    const message = (text || draft).trim();
    if (!message || running) return;
    setDraft("");
    setError("");
    setRunning(true);
    setMessages((current) => [...current, toMessage({ role: "user", content: message })]);
    const controller = new AbortController();
    controllerRef.current = controller;
    try {
      const response = await assistantApi.chat(
        { message, conversation_id: conversationId },
        { signal: controller.signal }
      );
      setConversationId(response.conversation_id);
      localStorage.setItem(STORAGE_KEY, response.conversation_id);
      setMessages((current) => [
        ...current,
        toMessage({
          role: "assistant",
          content: response.reply,
          components: response.components,
          warnings: response.warnings,
          id: response.message_id,
        }),
      ]);
      if (response.suggestions?.length) setSuggestions(response.suggestions);
      await reloadConversations();
    } catch (requestError) {
      if (requestError.message !== "Request cancelled.") setError(requestError.message);
    } finally {
      controllerRef.current = null;
      setRunning(false);
    }
  }

  async function copyMessage(message) {
    try {
      await navigator.clipboard.writeText(message.text || "");
      setCopiedId(message.id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      setError("The response could not be copied.");
    }
  }

  return (
    <Page
      emoji="🤖"
      title="StockWise assistant"
      description="Ask about stock, demand, expiry, sales and purchasing. Quantities come from the validated backend tools, models and purchasing optimizer."
    >
      <Card emoji="💬" title="Conversation" tone="purple">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div className="min-w-[12rem] flex-1">
            <Select
              aria-label="Conversation history"
              value={conversationId || ""}
              onChange={(event) => loadConversation(event.target.value)}
            >
              <option value="">New conversation</option>
              {conversations.map((conversation) => (
                <option key={conversation.id} value={conversation.id}>
                  {conversation.title || "Conversation"} · {conversation.message_count} messages
                </option>
              ))}
            </Select>
          </div>
          <Button type="button" variant="secondary" onClick={newChat}>
            New chat
          </Button>
          {conversationId && (
            <>
              <Button type="button" variant="danger" onClick={removeConversation}>
                Delete
              </Button>
              {running && (
                <Button type="button" variant="secondary" onClick={() => controllerRef.current?.abort()}>
                  Cancel
                </Button>
              )}
            </>
          )}
        </div>

        <div
          ref={transcriptRef}
          className="max-h-[36rem] min-h-[16rem] space-y-4 overflow-y-auto pr-1"
          aria-live="polite"
          aria-label="Assistant conversation"
        >
          {messages.length === 0 && (
            <p className="text-sm text-slate-500">Choose a suggestion or ask a question about your restaurant.</p>
          )}
          {messages.map((message) =>
            message.role === "user" ? (
              <div key={message.id} className="ml-auto max-w-3xl rounded-2xl rounded-br-md bg-gradient-to-br from-emerald-600 to-teal-700 px-4 py-3 text-sm text-white shadow-sm">
                <p className="whitespace-pre-wrap">{message.text}</p>
              </div>
            ) : (
              <div key={message.id} className="mr-auto max-w-4xl space-y-3 rounded-2xl rounded-bl-md border border-violet-100 bg-violet-50/80 px-4 py-3 text-sm text-slate-800">
                <MarkdownText text={message.text} />
                {(message.components || []).map((component) => (
                  <AssistantComponent key={component.id || `${component.type}-${Math.random()}`} component={component} />
                ))}
                {(message.warnings || []).slice(0, 2).map((warning) => (
                  <p key={warning} className="text-xs font-medium text-orange-800">{warning}</p>
                ))}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => copyMessage(message)}
                    className="text-xs font-semibold text-violet-700 underline decoration-violet-300 underline-offset-2 hover:text-violet-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet-600"
                  >
                    {copiedId === message.id ? "Copied" : "Copy"}
                  </button>
                </div>
              </div>
            )
          )}
          {running && (
            <div className="mr-auto flex items-center gap-2 text-sm text-violet-700" role="status">
              <span className="inline-flex h-2 w-2 animate-pulse rounded-full bg-violet-600" aria-hidden="true" />
              Checking validated records and calculations…
            </div>
          )}
        </div>

        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}

        <div className="mt-3 flex flex-wrap gap-2">
          {suggestions.slice(0, 4).map((suggestion) => (
            <Button key={suggestion} type="button" variant="secondary" disabled={running} onClick={() => send(suggestion)}>
              {suggestion}
            </Button>
          ))}
        </div>

        <form
          className="mt-4 flex gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            send();
          }}
        >
          <div className="flex-1">
            <TextInput
              value={draft}
              aria-label="Message"
              placeholder="Ask about an ingredient, stock, expiry, sales or this week's purchases"
              onChange={(event) => setDraft(event.target.value)}
            />
          </div>
          <Button variant="ai" disabled={running || !draft.trim()} type="submit">
            {running ? "Working…" : "Send"}
          </Button>
        </form>
      </Card>
    </Page>
  );
}
