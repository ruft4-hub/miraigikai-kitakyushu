import { PAID_AI_ENABLED, paidAiDisabledResponse } from "@/lib/ai/paid-ai-enabled";
import { createAdminMcpHandler } from "@/features/mcp/server/create-handler";

export const maxDuration = 300;
export const dynamic = "force-dynamic";

const handler = PAID_AI_ENABLED
  ? createAdminMcpHandler()
  : async (
      ..._args: Parameters<ReturnType<typeof createAdminMcpHandler>>
    ) => paidAiDisabledResponse();

export { handler as GET, handler as POST, handler as DELETE };
