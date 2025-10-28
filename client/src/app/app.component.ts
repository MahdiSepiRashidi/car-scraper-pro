import { Component, inject, OnInit, PLATFORM_ID } from '@angular/core';
import { NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { NgxSpinnerModule } from "ngx-spinner";
import { AuthService } from './services/auth.service';
import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import { filter } from 'rxjs';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, NgxSpinnerModule],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss'
})
export class AppComponent implements OnInit {
  private _authService = inject(AuthService);
  private _platformId = inject(PLATFORM_ID);
  private router = inject(Router);
  private doc = inject(DOCUMENT);

  ngOnInit(): void {
    if (isPlatformBrowser(this._platformId)) {
      const loggedInUserStr = this.doc?.defaultView?.localStorage?.getItem('loggedInUser');
      if (loggedInUserStr) {
        this._authService.setCurrentUser(JSON.parse(loggedInUserStr));
      }

      this.router.events.pipe(filter(e => e instanceof NavigationEnd)).subscribe(() => {
        this.doc.body.classList.remove('lock', 'hide-vertical-scroll', 'overflow-hidden', 'cdk-global-scrollblock');
        this.doc.body.style.overflow = '';
        this.doc.documentElement.style.overflow = '';
      });
    }
  }
}