import { CommonModule, isPlatformBrowser } from '@angular/common';
import { Component, ElementRef, HostListener, inject, NgZone, OnInit, PLATFORM_ID, signal, ViewChild } from '@angular/core';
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
export class HeroSearchComponent implements OnInit {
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

  @HostListener('window:resize')
  onResize() {
    this.safeUpdateIsMobile();
  }

  ngOnInit(): void {
    this.safeUpdateIsMobile();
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