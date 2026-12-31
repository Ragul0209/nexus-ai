import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import { setSessionExpiredHandler, tokenStore } from "../services/api";
import * as authService from "../services/auth";
import type { User } from "../types/api";

interface Auth {
  isLoggedIn: boolean;
  user: User | undefined; // undefined while it is loading
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const client = useQueryClient();
  const [token, setToken] = useState(tokenStore.get);
  const [sessionExpired, setSessionExpired] = useState(false);

  const end = useCallback(
    (expired: boolean) => {
      tokenStore.clear();
      // The next user of this tab must not see the data of this one.
      client.clear();
      setToken(null);
      setSessionExpired(expired);
    },
    [client],
  );

  useEffect(() => {
    setSessionExpiredHandler(() => end(true));
    return () => setSessionExpiredHandler(() => {});
  }, [end]);

  const { data: user } = useQuery({
    queryKey: ["me"],
    queryFn: authService.getCurrentUser,
    enabled: token !== null,
  });

  async function login(email: string, password: string) {
    const newToken = await authService.login(email, password);
    client.clear();
    tokenStore.set(newToken);
    setSessionExpired(false);
    setToken(newToken);
  }

  return (
    <AuthContext
      value={{
        isLoggedIn: token !== null,
        user,
        sessionExpired,
        login,
        logout: () => end(false),
      }}
    >
      {children}
    </AuthContext>
  );
}

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth needs an AuthProvider around it");
  return auth;
}
