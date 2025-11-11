import { Component, inject, OnInit, PLATFORM_ID } from '@angular/core';
import { NavigationStart, NavigationEnd, NavigationCancel, NavigationError, Router, RouterOutlet } from '@angular/router';
import { AuthService } from './services/auth.service';
import { AsyncPipe, DOCUMENT, isPlatformBrowser } from '@angular/common';
import { filter } from 'rxjs';
import { LoadingService } from './services/loading.service';
import { LoadingComponent } from "./components/loading/loading.component";

@Component({
  selector: 'app-root',
  imports: [
    RouterOutlet,
    AsyncPipe,
    LoadingComponent
  ],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss'
})
export class AppComponent {
  private _authService = inject(AuthService);
  private _platformId = inject(PLATFORM_ID);
  private router = inject(Router);
  private doc = inject(DOCUMENT);
  private loading = inject(LoadingService);

  loadingActive$ = this.loading.active$;

  constructor() {
    if (isPlatformBrowser(this._platformId)) {
      this.router.events.pipe(filter(e => e instanceof NavigationEnd)).subscribe(() => {
        this.doc.body.classList.remove('lock', 'hide-vertical-scroll', 'overflow-hidden', 'cdk-global-scrollblock');
        this.doc.body.style.overflow = '';
        this.doc.documentElement.style.overflow = '';
      });

      this.router.events.subscribe(evt => {
        if (evt instanceof NavigationStart) {
          this.loading.showGlobal();
        }
        if (evt instanceof NavigationEnd || evt instanceof NavigationCancel || evt instanceof NavigationError) {
          this.loading.hideGlobal();
        }
      });

      const loggedInUserStr = this.doc?.defaultView?.localStorage?.getItem('loggedInUser');
      if (loggedInUserStr) {
        this._authService?.setCurrentUser(JSON.parse(loggedInUserStr));
      }
    }
  }
}