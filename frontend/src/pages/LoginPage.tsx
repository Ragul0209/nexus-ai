import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { AuthCard } from "../components/AuthCard";
import { Button } from "../components/Button";
import { ErrorMessage } from "../components/ErrorMessage";
import { TextField } from "../components/TextField";
import { useAuth } from "../context/AuthContext";

export function LoginPage() {
  const { isLoggedIn, sessionExpired, login } = useAuth();
  const { state } = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const submit = useMutation({ mutationFn: () => login(email, password) });

  // Back to the page that asked for the login.
  if (isLoggedIn) return <Navigate to={state?.from ?? "/"} replace />;

  return (
    <AuthCard title="Log in">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          submit.mutate();
        }}
      >
        {sessionExpired && !submit.error && (
          <p role="status" className="text-sm text-muted">
            Your session has expired. Log in again to continue.
          </p>
        )}
        <TextField
          label="Email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <ErrorMessage error={submit.error} />
        <Button type="submit" className="w-full" disabled={submit.isPending}>
          {submit.isPending ? "Logging in…" : "Log in"}
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        No account yet?{" "}
        <Link to="/register" className="font-medium text-accent underline">
          Create one
        </Link>
      </p>
    </AuthCard>
  );
}
