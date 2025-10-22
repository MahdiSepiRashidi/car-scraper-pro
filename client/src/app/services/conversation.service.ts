import { isPlatformBrowser } from '@angular/common';
import { inject, Injectable, PLATFORM_ID } from '@angular/core';

@Injectable({
  providedIn: 'root'
})
export class ConversationService {
  private _platformId = inject(PLATFORM_ID);
  readonly storageKey: string = 'chat.conversationId'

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

    console.log(this.id);

    return id;
  }
  
  reset(): void {
    this.id = null;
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
