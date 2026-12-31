import { useState } from "react";
import { useParams } from "react-router";

import { Button } from "../components/Button";
import { ChatThread } from "../components/ChatThread";
import { ConversationList } from "../components/ConversationList";

export function ChatPage() {
  const { workspaceId, conversationId } = useParams();
  const [showList, setShowList] = useState(false); // small screens only

  return (
    <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-[15rem_minmax(0,1fr)]">
      <aside aria-label="Conversations" className="space-y-3">
        <Button
          look="plain"
          className="w-full md:hidden"
          aria-expanded={showList}
          onClick={() => setShowList(!showList)}
        >
          {showList ? "Hide conversations" : "Show conversations"}
        </Button>
        <div className={showList ? "" : "max-md:hidden"}>
          <ConversationList workspaceId={workspaceId!} openId={conversationId} />
        </div>
      </aside>
      {/* The key separates the conversations: an answer that is still being
          written must not appear in another one. */}
      <ChatThread
        key={conversationId ?? "new"}
        workspaceId={workspaceId!}
        conversationId={conversationId}
      />
    </div>
  );
}
