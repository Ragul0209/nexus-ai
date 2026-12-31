import type { User } from "../types/api";
import { api } from "./api";

export async function login(email: string, password: string): Promise<string> {
  // The login endpoint wants a form, and calls the email "username".
  const form = new URLSearchParams({ username: email, password });
  const { data } = await api.post<{ access_token: string }>("/auth/login", form);
  return data.access_token;
}

export async function register(username: string, email: string, password: string) {
  await api.post("/auth/register", { username, email, password });
}

export async function getCurrentUser(): Promise<User> {
  return (await api.get<User>("/auth/me")).data;
}
