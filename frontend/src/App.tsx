import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import axios from "axios";
import { useState } from "react";
import { Route, Routes } from "react-router";

import { ProtectedLayout } from "./components/ProtectedLayout";
import { WorkspaceLayout } from "./components/WorkspaceLayout";
import { AuthProvider } from "./context/AuthContext";
import { BenchmarkPage } from "./pages/BenchmarkPage";
import { ChatPage } from "./pages/ChatPage";
import { DebugPage } from "./pages/DebugPage";
import { DocumentPage } from "./pages/DocumentPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { ExplainPage } from "./pages/ExplainPage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { RegisterPage } from "./pages/RegisterPage";
import { SchemaPage } from "./pages/SchemaPage";
import { SearchPage } from "./pages/SearchPage";
import { WorkspacesPage } from "./pages/WorkspacesPage";

function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Trying again helps if the server is busy, but not if it said no.
        retry: (count, error) =>
          count < 1 && !(axios.isAxiosError(error) && (error.response?.status ?? 500) < 500),
      },
    },
  });
}

export function App() {
  const [client] = useState(createQueryClient);
  return (
    <QueryClientProvider client={client}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route element={<ProtectedLayout />}>
            <Route path="/" element={<WorkspacesPage />} />
            <Route path="/schema" element={<SchemaPage />} />
            <Route path="/benchmark" element={<BenchmarkPage />} />
            <Route path="/workspaces/:workspaceId" element={<WorkspaceLayout />}>
              <Route index element={<DocumentsPage />} />
              <Route path="documents/:documentId" element={<DocumentPage />} />
              <Route path="chat/:conversationId?" element={<ChatPage />} />
              <Route path="search" element={<SearchPage />} />
              <Route path="debug" element={<DebugPage />} />
              <Route path="explain" element={<ExplainPage />} />
            </Route>
          </Route>
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </AuthProvider>
    </QueryClientProvider>
  );
}
