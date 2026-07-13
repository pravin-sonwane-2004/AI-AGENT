import { createAsyncThunk, createSlice, nanoid, PayloadAction } from "@reduxjs/toolkit";
import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Sentiment = "Positive" | "Neutral" | "Negative" | "Mixed";
export type Priority = "Low" | "Medium" | "High";

export interface InteractionDraft {
  hcp_name: string | null;
  interaction_date: string | null;
  interaction_type: string | null;
  product_discussed: string | null;
  sentiment: Sentiment | null;
  outcome_status: string | null;
  materials_shared: string[];
  samples_provided: string[];
  summary: string | null;
  attendees: string[];
  next_steps: string | null;
  follow_up_date: string | null;
  follow_up_type: string | null;
  follow_up_owner: string | null;
  priority: Priority | null;
  consent_confirmed: boolean | null;
  interaction_id: number | null;
  saved: boolean;
  updated_at: string | null;
}

export interface ToolCall {
  name: string;
  action: string;
  message: string;
  patch: Record<string, unknown>;
}

export interface ChatMessage {
  id: string;
  role: "assistant" | "user";
  content: string;
  toolCalls?: ToolCall[];
}

interface ChatResponsePayload {
  assistant: string;
  draft: InteractionDraft;
  tool_calls: ToolCall[];
}

interface CrmState {
  sessionId: string;
  draft: InteractionDraft;
  messages: ChatMessage[];
  toolCalls: ToolCall[];
  status: "idle" | "loading" | "failed";
  error: string | null;
}

const emptyDraft: InteractionDraft = {
  hcp_name: null,
  interaction_date: null,
  interaction_type: null,
  product_discussed: null,
  sentiment: null,
  outcome_status: null,
  materials_shared: [],
  samples_provided: [],
  summary: null,
  attendees: [],
  next_steps: null,
  follow_up_date: null,
  follow_up_type: null,
  follow_up_owner: null,
  priority: null,
  consent_confirmed: null,
  interaction_id: null,
  saved: false,
  updated_at: null,
};

const makeSessionId = () => {
  const cryptoId = crypto.randomUUID?.();
  return cryptoId ?? `session-${Date.now()}`;
};

export const sendMessage = createAsyncThunk<
  ChatResponsePayload,
  { message: string; sessionId: string },
  { rejectValue: string }
>(
  "crm/sendMessage",
  async ({ message, sessionId }, { rejectWithValue }) => {
    try {
      const response = await axios.post(`${API_URL}/api/chat`, {
        session_id: sessionId,
        message,
      });
      return response.data as ChatResponsePayload;
    } catch (error) {
      if (axios.isAxiosError(error)) {
        const detail = error.response?.data?.detail;
        if (typeof detail === "string") {
          return rejectWithValue(detail);
        }
      }

      return rejectWithValue("The assistant could not process that request.");
    }
  },
);

export const resetDraft = createAsyncThunk("crm/resetDraft", async (sessionId: string) => {
  const response = await axios.post(`${API_URL}/api/sessions/${sessionId}/reset`);
  return response.data as InteractionDraft;
});

const initialState: CrmState = {
  sessionId: makeSessionId(),
  draft: emptyDraft,
  messages: [
    {
      id: nanoid(),
      role: "assistant",
      content: "Ready to log the HCP interaction.",
    },
  ],
  toolCalls: [],
  status: "idle",
  error: null,
};

const crmSlice = createSlice({
  name: "crm",
  initialState,
  reducers: {
    queuedUserMessage(state, action: PayloadAction<string>) {
      state.messages.push({
        id: nanoid(),
        role: "user",
        content: action.payload,
      });
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(sendMessage.pending, (state) => {
        state.status = "loading";
        state.error = null;
      })
      .addCase(sendMessage.fulfilled, (state, action) => {
        state.status = "idle";
        state.draft = action.payload.draft;
        state.toolCalls = action.payload.tool_calls;
        state.messages.push({
          id: nanoid(),
          role: "assistant",
          content: action.payload.assistant,
          toolCalls: action.payload.tool_calls,
        });
      })
      .addCase(sendMessage.rejected, (state, action) => {
        const errorMessage =
          action.payload ??
          action.error.message ??
          "The assistant could not process that request.";

        state.status = "failed";
        state.error = errorMessage;
        state.messages.push({
          id: nanoid(),
          role: "assistant",
          content: `I could not update the form. ${errorMessage}`,
        });
      })
      .addCase(resetDraft.fulfilled, (state, action) => {
        state.draft = action.payload;
        state.toolCalls = [];
        state.messages = [
          {
            id: nanoid(),
            role: "assistant",
            content: "New interaction draft started.",
          },
        ];
      });
  },
});

export const { queuedUserMessage } = crmSlice.actions;
export default crmSlice.reducer;
