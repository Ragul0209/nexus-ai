// The shapes that the backend sends. See backend/app/schemas.

export interface User {
  id: string;
  username: string;
  email: string;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
}
