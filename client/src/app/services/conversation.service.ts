import { isPlatformBrowser } from '@angular/common';
import { inject, Injectable, PLATFORM_ID } from '@angular/core';
import { Bubble } from '../models/types';

type ChatSession = {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  history: Bubble[];
};

@Injectable({
  providedIn: 'root'
})
export class ConversationService {
  private _platformId = inject(PLATFORM_ID);
  readonly storageKey: string = 'chat.conversationId';
  private readonly sessionsKey: string = 'chat.sessions.v1';

  get id(): string | null {
    if (isPlatformBrowser(this._platformId)) {
      return localStorage.getItem(this.storageKey)
    }
    return null;
  }

  set id(value: string | null) {
    if (isPlatformBrowser(this._platformId)) {
      if (value)
        localStorage.setItem(this.storageKey, value);
      else
        localStorage.removeItem(this.storageKey);
    }
  }

  ensure(): string {
    const existing = this.id;

    if (existing) return existing;

    const id = this.generateUuid();
    this.id = id;
    this.upsertSession({
      id,
      title: 'New chat',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      history: [],
    });

    return id;
  }

  reset(): void {
    this.id = null;
  }

  startNewSession(): string {
    const id = this.generateUuid();
    const now = new Date().toISOString();
    this.id = id;
    this.upsertSession({
      id,
      title: 'New chat',
      createdAt: now,
      updatedAt: now,
      history: [],
    });
    return id;
  }

  listSessions(): ChatSession[] {
    return this.readSessions()
      .sort((a, b) => (a.updatedAt < b.updatedAt ? 1 : -1));
  }

  getSession(sessionId: string): ChatSession | null {
    return this.readSessions().find(s => s.id === sessionId) ?? null;
  }

  setActiveSession(sessionId: string): void {
    this.id = sessionId;
  }

  saveHistory(sessionId: string, history: Bubble[]): void {
    const existing = this.getSession(sessionId);
    const now = new Date().toISOString();
    const title = this.deriveTitle(history, existing?.title);

    this.upsertSession({
      id: sessionId,
      title,
      createdAt: existing?.createdAt ?? now,
      updatedAt: now,
      history: history ?? [],
    });
  }

  private deriveTitle(history: Bubble[], currentTitle?: string): string {
    if (currentTitle && currentTitle !== 'New chat') return currentTitle;
    const firstUser = (history || []).find(b => b.role === 'user' && !!b.text)?.text?.trim();
    if (!firstUser) return currentTitle || 'New chat';
    return firstUser.length > 48 ? `${firstUser.slice(0, 48)}...` : firstUser;
  }

  private readSessions(): ChatSession[] {
    if (!isPlatformBrowser(this._platformId)) return [];
    try {
      const raw = localStorage.getItem(this.sessionsKey);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  private writeSessions(sessions: ChatSession[]): void {
    if (!isPlatformBrowser(this._platformId)) return;
    localStorage.setItem(this.sessionsKey, JSON.stringify(sessions));
  }

  private upsertSession(session: ChatSession): void {
    const sessions = this.readSessions();
    const idx = sessions.findIndex(s => s.id === session.id);
    if (idx >= 0) {
      sessions[idx] = session;
    } else {
      sessions.push(session);
    }
    this.writeSessions(sessions);
  }

  private generateUuid(): string {
    if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
      return (crypto as any).randomUUID();
    }

    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
      const r = (Math.random() * 16) | 0, v = c === 'x' ? r : (r & 0x3) | 0x8;
      return v.toString(16);
    });
  }
}
