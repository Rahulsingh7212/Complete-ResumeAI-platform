import NextAuth, { type NextAuthOptions } from "next-auth";
import CredentialsProvider from "next-auth/providers/credentials";
import GoogleProvider from "next-auth/providers/google";
import { cookies } from "next/headers";
import axios from "axios";
import type { AuthResponse } from "@/types";

const backend = axios.create({
  baseURL: process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000",
  timeout: 15000,
});

async function setSessionCookies(auth: AuthResponse) {
  const options = {
    path: "/",
    sameSite: "lax" as const,
    secure: process.env.NEXTAUTH_URL?.startsWith("https://") ?? process.env.NODE_ENV === "production",
  };
  const jar = await cookies();
  jar.set("access_token", auth.access_token, options);
  jar.set("refresh_token", auth.refresh_token, options);
}

const authOptions: NextAuthOptions = {
  providers: [
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID!,
      clientSecret: process.env.GOOGLE_CLIENT_SECRET!,
    }),
    CredentialsProvider({
      name: "credentials",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
      },
      async authorize(credentials) {
        if (!credentials?.email || !credentials.password) return null;
        try {
          const { data } = await backend.post<AuthResponse>("/auth/login", {
            email: credentials.email,
            password: credentials.password,
          });
          await setSessionCookies(data);
          return { id: data.user.id, email: data.user.email };
        } catch {
          return null;
        }
      },
    }),
  ],
  callbacks: {
    async signIn({ account }) {
      if (account?.provider !== "google") return true;
      if (!account.id_token) return false;
      try {
        const { data } = await backend.post<AuthResponse>("/auth/oauth", { id_token: account.id_token });
        await setSessionCookies(data);
        return true;
      } catch {
        return false;
      }
    },
  },
  pages: { signIn: "/login" },
  session: { strategy: "jwt" },
  secret: process.env.NEXTAUTH_SECRET,
};

const handler = NextAuth(authOptions);
export { handler as GET, handler as POST };
