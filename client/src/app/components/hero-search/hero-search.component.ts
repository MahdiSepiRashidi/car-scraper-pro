import { CommonModule, isPlatformBrowser } from '@angular/common';
import {
  Component, ElementRef, HostListener, NgZone, PLATFORM_ID,
  ViewChild, DestroyRef, inject, AfterViewInit, ChangeDetectionStrategy,
  ChangeDetectorRef, signal, OnDestroy
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatDialog } from '@angular/material/dialog';
import { finalize, timeout } from 'rxjs';
import { ChatService } from '../../services/chat.service';
import { ConversationService } from '../../services/conversation.service';
import { CarService } from '../../services/car.service';
import { Bubble } from '../../models/types';
import { ChatResponse } from '../../models/chat-model';
import { AnalysisResponse } from '../../models/car-response-model';
import { AutoCheckDialogComponent } from '../analysis/auto-check-dialog/auto-check-dialog.component';

@Component({
  selector: 'app-hero-search',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './hero-search.component.html',
  styleUrls: ['./hero-search.component.scss'],
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HeroSearchComponent implements AfterViewInit, OnDestroy {
  private readonly _chatService = inject(ChatService);
  private readonly _conversationService = inject(ConversationService);
  private readonly _carService = inject(CarService);
  private readonly _router = inject(Router);
  private readonly _platformId = inject(PLATFORM_ID);
  private readonly _zone = inject(NgZone);
  private readonly _destroyRef = inject(DestroyRef);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly dialog = inject(MatDialog);
  private readonly MOBILE_TEXT = 'Ready when you are';
  private readonly DESKTOP_TEXT = '✨ Ask me anything about deals and offers! Ready when you are. ';

  query = '';
  isListening = false;
  isMobile = false;

  loading = signal<boolean>(false);
  history = signal<Bubble[]>([]);
  chatSessions = signal<{ id: string; title: string; updatedAt: string }[]>([]);

  @ViewChild('q') qInput!: ElementRef<HTMLTextAreaElement>;
  @ViewChild('historyEl') historyEl!: ElementRef<HTMLDivElement>;

  animatedPlaceholder = '';
  private typingTimer?: number;
  private typingIndex = 0;
  private deleting = false;
  private typingDelay = 90;
  private pauseDelay = 1000;
  private isFocused = false;
  private typeText = this.DESKTOP_TEXT;
  private suppressAgentStatePush = false;

  @HostListener('window:resize')
  onResize() {
    this.safeUpdateIsMobile();
    this.setTypeTextForViewport();
  }

  ngAfterViewInit(): void {
    // Keep old chats saved, but do not auto-open them on page load/back navigation.
    // User can explicitly resume from session chips.
    this.refreshSessions();

    this.safeUpdateIsMobile();
    this.setTypeTextForViewport();
    if (isPlatformBrowser(this._platformId)) this.startTypingLoop();
  }

  ngOnDestroy(): void {
    this.stopTypingLoop();
  }

  get placeholderText(): string {
    if (this.isListening) return 'Listening… speak now';
    if (!this.isFocused && !this.query && this.animatedPlaceholder) return this.animatedPlaceholder;
    return this.isMobile
      ? 'Ready when you are'
      : '✨ Ask me anything about deals and offers! Ready when you are. ';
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
    // Typing from landing starts a fresh chat by default.
    if (this.history().length === 0) {
      this._conversationService.startNewSession();
    } else {
      this._conversationService.ensure();
    }
    this.pushUser(q);
    this.syncAgentState();
    this.query = '';
    this.callApi(q);
  }

  exitChat() {
    this.persistHistory();
    this._conversationService.startNewSession();
    this.history.set([]);
    this.clearAgentState();
    this.loading.set(false);
    this.query = '';
    this.refreshSessions();
    this.cdr.markForCheck();
  }

  openSession(sessionId: string): void {
    const session = this._conversationService.getSession(sessionId);
    if (!session) return;
    this._conversationService.setActiveSession(sessionId);
    this.history.set(session.history || []);
    this.syncAgentState();
    this.loading.set(false);
    this.query = '';
    this.refreshSessions();
    this.scrollToBottom();
    this.cdr.markForCheck();
  }

  goToOldSchool() {
    this.exitChat();
    setTimeout(() => {
      const el = document.querySelector('.old-school');
      if (el) el.scrollIntoView({ behavior: 'smooth' });
    }, 100);
  }

  navigateToFullListings(analysisData: AnalysisResponse) {
    this._carService.setCurrentData(analysisData);
    // Navigate to deals tab instead of analysis overview
    if (isPlatformBrowser(this._platformId)) {
      window.open('/analysis?tab=deals', '_blank');
    }
  }

  openNegotiateDialog(analysisData: AnalysisResponse) {
    this._carService.setCurrentData(analysisData);
    this.dialog.open(AutoCheckDialogComponent, {
      width: '420px',
      panelClass: 'bd-dialog',
    });
  }

  private safeUpdateIsMobile() {
    if (!isPlatformBrowser(this._platformId)) return;
    this._zone.runOutsideAngular(() => {
      const isNowMobile = window.matchMedia('(max-width: 640px)').matches;
      this._zone.run(() => (this.isMobile = isNowMobile));
    });
  }

  private scrollToBottom(): void {
    setTimeout(() => {
      const el = this.historyEl?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }

  private pushUser(text: string): void {
    this.history.update(h => [...h, { role: 'user', text }]);
    this.persistHistory();
    this.loading.set(true);
    this.scrollToBottom();
  }

  private callApi(text: string) {
    this._chatService.sendMessage(text)
      .pipe(
        timeout(25000),
        takeUntilDestroyed(this._destroyRef),
        finalize(() => this.loading.set(false))
      )
      .subscribe({
        next: (res) => {
          const agentText = res?.message?.trim() || "I couldn't process that. Please try again.";
          this.history.update(h => [...h, { role: 'agent', text: agentText, meta: res ?? undefined }]);
          this.persistHistory();
          this.scrollToBottom();
        },
        error: (err) => {
          const msg = err?.name === 'TimeoutError'
            ? 'Request timed out. Please try again.'
            : (err?.error?.message ?? err?.message ?? 'Unknown error');
          this.history.update(h => [...h, { role: 'agent', text: `error: ${msg}` }]);
          this.persistHistory();
          this.scrollToBottom();
        }
      });
  }

  private persistHistory(): void {
    const conversationId = this._conversationService.ensure();
    this._conversationService.saveHistory(conversationId, this.history());
    this.refreshSessions();
  }

  private refreshSessions(): void {
    const sessions = this._conversationService.listSessions().map(s => ({
      id: s.id,
      title: s.title,
      updatedAt: s.updatedAt,
    }));
    this.chatSessions.set(sessions);
  }

  @HostListener('window:popstate')
  onPopState(): void {
    // Browser back from chat should return user to landing state.
    if (this.history().length > 0) {
      this.suppressAgentStatePush = true;
      this.history.set([]);
      this.loading.set(false);
      this.query = '';
      this.suppressAgentStatePush = false;
      this.cdr.markForCheck();
    }
  }

  @HostListener('window:bd:go-home')
  onGoHomeEvent(): void {
    this.suppressAgentStatePush = true;
    this.history.set([]);
    this.loading.set(false);
    this.query = '';
    this.clearAgentState();
    this.suppressAgentStatePush = false;
    this.cdr.markForCheck();
  }

  private syncAgentState(): void {
    if (!isPlatformBrowser(this._platformId) || this.suppressAgentStatePush) return;
    const st = window.history.state || {};
    if (st?.flow === 'agent') return;
    window.history.pushState({ ...st, flow: 'agent' }, '');
  }

  private clearAgentState(): void {
    if (!isPlatformBrowser(this._platformId)) return;
    const st = window.history.state || {};
    if (st?.flow !== 'agent') return;
    const next = { ...st };
    delete next.flow;
    window.history.replaceState(next, '');
  }

  hasRenderableAnalysis(meta?: Partial<ChatResponse>): boolean {
    const analysis = meta?.analysis_data as Partial<AnalysisResponse> | null | undefined;
    return !!analysis
      && typeof analysis.total_active_ads === 'number'
      && !!analysis.past_3_months_stats;
  }

  onKeyDown(e: KeyboardEvent): void {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      this.onSubmit();
    }
  }

  private setTypeTextForViewport(): void {
    const newText = this.isMobile ? this.MOBILE_TEXT : this.DESKTOP_TEXT;
    if (this.typeText === newText) return;

    this.typeText = newText;
    this.typingIndex = 0;
    this.deleting = false;
    this.animatedPlaceholder = '';

    if (!this.isFocused && !(this.query?.length > 0) && !this.isListening && isPlatformBrowser(this._platformId)) {
      this.stopTypingLoop();
      this.startTypingLoop();
    }
    this.cdr.markForCheck();
  }

  private startTypingLoop(): void {
    this.stopTypingLoop();

    const tick = () => {
      if (this.isFocused || (this.query?.length ?? 0) > 0 || this.isListening) {
        this.animatedPlaceholder = '';
        this.typingTimer = window.setTimeout(tick, this.typingDelay);
        this.cdr.markForCheck();
        return;
      }

      if (!this.deleting) {
        this.typingIndex = Math.min(this.typingIndex + 1, this.typeText.length);
        this.animatedPlaceholder = this.typeText.slice(0, this.typingIndex);

        if (this.typingIndex === this.typeText.length) {
          this.deleting = true;
          this.typingTimer = window.setTimeout(tick, this.pauseDelay);
          this.cdr.markForCheck();
          return;
        }
      } else {
        // Instant disappear instead of backspace animation
        this.typingIndex = 0;
        this.animatedPlaceholder = '';
        this.deleting = false;
        this.typingTimer = window.setTimeout(tick, this.pauseDelay);
        this.cdr.markForCheck();
        return;
      }

      this.typingTimer = window.setTimeout(tick, this.typingDelay);
      this.cdr.markForCheck();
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
    this.cdr.markForCheck();
  }

  onBlur(): void {
    this.isFocused = false;
    if (isPlatformBrowser(this._platformId)) this.startTypingLoop();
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
