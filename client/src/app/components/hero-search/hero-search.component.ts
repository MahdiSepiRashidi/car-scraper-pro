import { CommonModule } from '@angular/common';
import { Component, ElementRef, inject, OnDestroy, OnInit, signal, ViewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ChatService } from '../../services/chat.service';
import { Bubble } from '../../models/types';

@Component({
  selector: 'app-hero-search',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './hero-search.component.html',
  styleUrls: ['./hero-search.component.scss'],
})
export class HeroSearchComponent implements OnInit, OnDestroy {
  private _chatService = inject(ChatService);
  private _platformId = inject(PLATFORM_ID);
  private _zone = inject(NgZone);

  query = '';
  isListening = false;

  input = signal<string>('');
  loading = signal<boolean>(false);
  history = signal<Bubble[]>([]);

  isMobile = false;

  @ViewChild('q') qInput!: ElementRef<HTMLTextAreaElement>;
  @ViewChild('historyEl') historyEl!: ElementRef<HTMLDivElement>;

  animatedPlaceholder = '';
  private typeText = 'Ask BoomDeal...';
  private typingTimer?: number;
  private typingIndex = 0;
  private deleting = false;
  private typingDelay = 90;
  private pauseDelay = 1000;
  private isFocused = false;

  ngOnInit(): void {
    this.startTypingLoop();
  }

  ngOnDestroy(): void {
    this.stopTypingLoop();
  }

  focusSearch() {
    if (this.qInput?.nativeElement) {
      this.qInput.nativeElement.focus();
    }
  }

  toggleMic(e?: Event) {
    if (e) e.stopPropagation();
    this.isListening = !this.isListening;

    if (this.isListening) this.focusSearch();
  }

  onSubmit() {
    const q = this.query?.trim();
    if (!q || this.loading()) return;
    this.pushUser(q);
    this.query = '';
    this.callApi(q);
  }

  private safeUpdateIsMobile() {
    if (!isPlatformBrowser(this._platformId)) return;
    this._zone.runOutsideAngular(() => {
      const isNowMobile = window.matchMedia('(max-width: 640px)').matches;
      this._zone.run(() => (this.isMobile = isNowMobile));
    });
  }

  private scrollToBottom(): void {
    queueMicrotask(() => {
      const el = this.historyEl.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    })
  }

  private pushUser(text: string): void {
    this.history.update(h => [...h, { role: 'user', text }]);
    this.loading.set(true);
    this.scrollToBottom();
  }

  private callApi(text: string) {
    console.log(text);

    this._chatService.sendMessage(text).subscribe({
      next: (res) => {
        this.loading.set(false);
        if (res) {
          const replyType = res.message ?? 'No response received.'
          const meta = res ? { ...res } : undefined;

          this.history.update(h => [...h, { role: 'agent', text: res.message, meta: res }]);
        }
        this.scrollToBottom();
      },
      error: (err) => {
        this.loading.set(false);
        const msg = err?.error?.message ?? err?.message ?? 'Unknown error';
        this.history.update(h => [...h, {
          role: 'agent',
          text: `error: ${msg}`,
          createdAt: new Date()
        }]);
        this.scrollToBottom();
      }
    });
  }

  onKeyDown(e: KeyboardEvent): void {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      this.onSubmit();
    }
  }

  private startTypingLoop(): void {
    this.stopTypingLoop();

    const tick = () => {
      if (this.isFocused || (this.query?.length ?? 0) > 0 || this.isListening) {
        this.animatedPlaceholder = '';
        this.typingTimer = window.setTimeout(tick, this.typingDelay);
        return;
      }

      if (!this.deleting) {
        this.typingIndex = Math.min(this.typingIndex + 1, this.typeText.length);
        this.animatedPlaceholder = this.typeText.slice(0, this.typingIndex);

        if (this.typingIndex === this.typeText.length) {
          this.deleting = true;
          this.typingTimer = window.setTimeout(tick, this.pauseDelay);
          return;
        }
      } else {
        this.typingIndex = Math.max(this.typingIndex - 1, 0);
        this.animatedPlaceholder = this.typeText.slice(0, this.typingIndex);

        if (this.typingIndex === 0) {
          this.deleting = false;
          this.typingTimer = window.setTimeout(tick, this.pauseDelay);
          return;
        }
      }

      this.typingTimer = window.setTimeout(tick, this.typingDelay);
    };

    this.typingTimer = window.setTimeout(tick, 300);
  }

  private stopTypingLoop(): void {
    if (this.typingTimer) {
      window.clearTimeout(this.typingTimer);
      this.typingTimer = undefined;
    }
  }

  onFocus(): void {
    this.isFocused = true;
    this.animatedPlaceholder = '';
  }

  onBlur(): void {
    this.isFocused = false;
    this.startTypingLoop();
  }

  micOffIcon = `
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
      <rect x="8" y="3" width="8" height="12" rx="4"></rect>
      <path d="M12 19v2"></path>
      <path d="M5 12a7 7 0 0 0 14 0"></path>
    </svg>`;
  micOnIcon = `
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8">
      <rect x="8" y="3" width="8" height="12" rx="4"></rect>
      <path d="M12 19v2"></path>
      <path d="M5 12a7 7 0 0 0 14 0" stroke-linecap="round"></path>
      <circle cx="19" cy="5" r="2.4" fill="currentColor"></circle>
    </svg>`;
}