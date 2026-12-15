import React, { useState } from "react";
import { Banner, Button, Card, Page, Stat, TextInput } from "../components/ui.jsx";
import { assistantApi, qty } from "../services/stockwise.js";

const SUGGESTIONS = [
  "What should I buy this week?",
  "Check my inventory.",
  "Which ingredients may run out?",
  "Analyze tomato purchases.",
];

const TOOL_LABELS = {
  get_inventory: "Inventory",
  get_demand_forecast: "Demand forecast",
  get_quality_life: "Quality life",
  generate_purchase_recommendation: "Purchasing optimizer",
  get_purchasing_summary: "Weekly purchasing check",
};

export default function AssistantPage() {
  const [draft, setDraft] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  async function send(text) {
    const message = (text || draft).trim();
    if (!message || running) return;
    setDraft("");
    setError("");
    setRunning(true);
    setMessages((current) => [...current, { role: "user", text: message }]);
    try {
      const response = await assistantApi.chat({ message, conversation_id: conversationId });
      setConversationId(response.conversation_id);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          text: response.reply,
          recommendations: response.recommendations || [],
          warnings: response.warnings || [],
          tools: response.tools_used || [],
        },
      ]);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setRunning(false);
    }
  }

  return (
    <Page
      emoji="🤖"
      title="AI assistant"
      description="Ask about stock and purchasing. Recommended quantities come from the purchasing optimizer, not from the assistant's own arithmetic."
    >
      <Card emoji="💬" title="Conversation" tone="purple">
        <div className="mb-3 flex flex-wrap gap-2">
          {SUGGESTIONS.map((suggestion) => (
            <Button key={suggestion} type="button" variant="secondary" disabled={running} onClick={() => send(suggestion)}>
              {suggestion}
            </Button>
          ))}
        </div>
        <div className="max-h-[32rem] space-y-3 overflow-y-auto pr-1">
          {messages.length === 0 && <p className="text-sm text-slate-500">Choose a suggestion or type a question about this week's purchasing.</p>}
          {messages.map((message, index) => (
            <div key={`${message.role}-${index}`} className={message.role === "user" ? "ml-auto max-w-3xl rounded-2xl rounded-br-md bg-gradient-to-br from-emerald-600 to-teal-700 px-4 py-3 text-sm text-white shadow-sm" : "mr-auto max-w-3xl space-y-3 rounded-2xl rounded-bl-md border border-violet-100 bg-violet-50/80 px-4 py-3 text-sm text-slate-800"}>
              <p className="whitespace-pre-wrap">{message.text}</p>
              {message.tools?.length > 0 && (
                <p className="text-xs text-slate-500">Checked: {[...new Set(message.tools)].map((tool) => TOOL_LABELS[tool] || tool).join(", ")}</p>
              )}
              {(message.recommendations || []).map((item) => (
                <div key={`${item.ingredient_name}-${item.requested_delivery_date}`} className="rounded-2xl bg-white p-3">
                  <div className="grid gap-3 md:grid-cols-3">
                    <Stat emoji="🥕" tone="green" label="Ingredient" value={item.ingredient_name} unit={item.unit} />
                    <Stat emoji="📦" tone="blue" label="Usable stock" value={qty(item.usable_stock)} unit={item.unit} />
                    <Stat emoji="📈" tone="orange" label="Predicted demand" value={qty(item.predicted_demand)} unit={item.unit} />
                    <Stat featured emoji="🛒" label="Recommended quantity" value={qty(item.recommended_quantity)} unit={item.unit} />
                    <Stat emoji="📅" tone="orange" label="Requested delivery" value={item.requested_delivery_date || "—"} />
                    <Stat emoji="💰" tone="green" label="Estimated cost" value={item.estimated_cost == null ? "—" : qty(item.estimated_cost)} />
                  </div>
                  {item.explanation && <p className="mt-2 text-sm text-slate-600">{item.explanation}</p>}
                  {(item.warnings || []).map((warning) => <div key={warning} className="mt-2"><Banner tone="warning">{warning}</Banner></div>)}
                </div>
              ))}
              {(message.warnings || []).map((warning) => <Banner key={warning} tone="warning">{warning}</Banner>)}
            </div>
          ))}
          {running && <p className="text-sm text-violet-700">Checking StockWise records...</p>}
        </div>
        {error && <div className="mt-3"><Banner tone="error">{error}</Banner></div>}
        <form className="mt-4 flex gap-2" onSubmit={(event) => { event.preventDefault(); send(); }}>
          <div className="flex-1">
            <TextInput value={draft} placeholder="Ask about an ingredient or this week's purchases" onChange={(event) => setDraft(event.target.value)} />
          </div>
          <Button variant="ai" disabled={running || !draft.trim()} type="submit">{running ? "Working..." : "Send"}</Button>
        </form>
      </Card>
    </Page>
  );
}
