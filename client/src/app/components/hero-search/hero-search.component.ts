import { CommonModule, isPlatformBrowser } from '@angular/common';
import {
  Component, ElementRef, HostListener, NgZone, OnInit, PLATFORM_ID,
  ViewChild, DestroyRef, inject, AfterViewInit, ChangeDetectionStrategy,
  signal
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ChatService } from '../../services/chat.service';
import { Bubble } from '../../models/types';

@Component({
  selector: 'app-hero-search',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './hero-search.component.html',
  styleUrls: ['./hero-search.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeroSearchComponent implements AfterViewInit {
  private readonly _chatService = inject(ChatService);
  private readonly _platformId = inject(PLATFORM_ID);
  private readonly _zone = inject(NgZone);
  private readonly _destroyRef = inject(DestroyRef);

  query = '';
  isListening = false;
  isMobile = false;

  loading = signal<boolean>(false);
  history = signal<Bubble[]>([]);

  @ViewChild('q') qInput!: ElementRef<HTMLTextAreaElement>;
  @ViewChild('historyEl') historyEl!: ElementRef<HTMLDivElement>;

  @HostListener('window:resize')
  onResize() { this.safeUpdateIsMobile(); }

  ngAfterViewInit(): void {
    this.safeUpdateIsMobile();
  }

  get placeholderText(): string {
    return this.isListening
      ? 'Listening… speak now'
      : (this.isMobile
        ? 'Ready when you are'
        : '✨ Ask me anything about deals and offers! Ready when you are. ');
  }

  focusSearch() {
    this.qInput?.nativeElement?.focus();
  }

  toggleMic(e?: Event) {
    e?.stopPropagation();
    this.isListening = !this.isListening;
    if (this.isListening) this.focusSearch();
  }

  onSubmit() {
    const q = this.query.trim();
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
      const el = this.historyEl?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }

  private pushUser(text: string): void {
    this.history.update(h => [...h, { role: 'user', text }]);
    this.loading.set(true);
    this.scrollToBottom();
  }

  private callApi(text: string) {
    this._chatService.sendMessage(text)
      .pipe(takeUntilDestroyed(this._destroyRef))
      .subscribe({
        next: (res) => {
          this.loading.set(false);
          if (res) {
            this.history.update(h => [...h, { role: 'agent', text: res.message, meta: res }]);
          }
          this.scrollToBottom();
        },
        error: (err) => {
          this.loading.set(false);
          const msg = err?.error?.message ?? err?.message ?? 'Unknown error';
          this.history.update(h => [...h, { role: 'agent', text: `error: ${msg}`, createdAt: new Date() }]);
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
}