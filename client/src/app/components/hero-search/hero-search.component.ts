import { CommonModule, isPlatformBrowser } from '@angular/common';
import {
  Component, ElementRef, ViewChild, inject, AfterViewInit, OnDestroy,
  ChangeDetectionStrategy, ChangeDetectorRef, NgZone, PLATFORM_ID, HostListener, DestroyRef, signal
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ChatService } from '../../services/chat.service';
import { Bubble } from '../../models/types';

type Phase = 'typing' | 'pause' | 'fade';

@Component({
  selector: 'app-hero-search',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './hero-search.component.html',
  styleUrls: ['./hero-search.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeroSearchComponent implements AfterViewInit, OnDestroy {

  private readonly cdr = inject(ChangeDetectorRef);
  private readonly zone = inject(NgZone);
  private readonly platformId = inject(PLATFORM_ID);
  private readonly destroyRef = inject(DestroyRef);
  private readonly chat = inject(ChatService);

  private readonly MOBILE_TEXT = 'Ready when you are';
  private readonly DESKTOP_TEXT = '✨ Ask me anything about deals and offers! Ready when you are. ';

  @ViewChild('q') qInput!: ElementRef<HTMLTextAreaElement>;
  @ViewChild('historyEl') historyEl!: ElementRef<HTMLDivElement>;

  query = '';
  isListening = false;
  isFocused = false;
  isMobile = false;

  loading = signal<boolean>(false);
  history = signal<Bubble[]>([]);

  placeholder = '';
  phase: Phase = 'typing';
  private fullText = this.DESKTOP_TEXT;
  private idx = 0;

  private typingDelayMs = 35;
  private pauseMs = 320;
  private fadeMs = 180;
  private pauseUntil = 0;

  private loopId?: number;

  @HostListener('window:resize')
  onResize() {
    if (!isPlatformBrowser(this.platformId)) return;
    const nowMobile = window.matchMedia('(max-width: 640px)').matches;
    if (nowMobile !== this.isMobile) {
      this.isMobile = nowMobile;
      this.fullText = this.isMobile ? this.MOBILE_TEXT : this.DESKTOP_TEXT;
      this.resetTypewriter();
    }
  }

  ngAfterViewInit(): void {
    if (!isPlatformBrowser(this.platformId)) return;

    this.query = '';
    if (this.qInput?.nativeElement) this.qInput.nativeElement.value = '';

    this.isMobile = window.matchMedia('(max-width: 640px)').matches;
    this.fullText = this.isMobile ? this.MOBILE_TEXT : this.DESKTOP_TEXT;

    this.startLoop();
  }

  ngOnDestroy(): void {
    this.stopLoop();
  }

  private startLoop(): void {
    this.stopLoop();
    this.zone.runOutsideAngular(() => {
      this.loopId = window.setInterval(() => this.zone.run(() => this.tick()), this.typingDelayMs);
    });
  }

  private stopLoop(): void {
    if (this.loopId) {
      clearInterval(this.loopId);
      this.loopId = undefined;
    }
  }

  private resetTypewriter(): void {
    this.phase = 'typing';
    this.idx = 0;
    this.placeholder = '';
    this.cdr.markForCheck();
  }

  private tick(): void {
    if (this.isFocused || this.isListening || (this.query?.length ?? 0) > 0) {
      if (this.placeholder) {
        this.placeholder = '';
        this.cdr.markForCheck();
      }
      return;
    }

    switch (this.phase) {
      case 'typing': {
        if (this.idx < this.fullText.length) {
          this.idx++;
          this.placeholder = this.fullText.slice(0, this.idx);
          this.cdr.markForCheck();

          if (this.idx === this.fullText.length) {
            this.phase = 'pause';
            this.pauseUntil = performance.now() + this.pauseMs;
          }
        }
        break;
      }

      case 'pause': {
        if (performance.now() >= this.pauseUntil) {
          this.phase = 'fade';
          setTimeout(() => {
            this.resetTypewriter();
          }, this.fadeMs);
        }
        break;
      }

      case 'fade':
        break;
    }
  }

  focusSearch(): void {
    this.qInput?.nativeElement?.focus();
  }

  onSubmit(): void {
    const q = this.query.trim();
    if (!q || this.loading()) return;

    this.history.update(h => [...h, { role: 'user', text: q }]);
    this.loading.set(true);
    this.scrollToBottom();

    this.query = '';
    if (this.qInput?.nativeElement) this.qInput.nativeElement.value = '';

    this.chat.sendMessage(q)
      .pipe(takeUntilDestroyed(this.destroyRef))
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

  private scrollToBottom(): void {
    queueMicrotask(() => {
      const el = this.historyEl?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }

  onFocus(): void {
    this.isFocused = true;
    this.placeholder = '';
    this.cdr.markForCheck();
  }

  onBlur(): void {
    this.isFocused = false;
  }

  toggleMic(e?: Event): void {
    e?.stopPropagation();
    this.isListening = !this.isListening;
    if (this.isListening) this.qInput?.nativeElement?.focus();
  }
}