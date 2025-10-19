import { CommonModule, isPlatformBrowser } from '@angular/common';
import { Component, Inject, PLATFORM_ID } from '@angular/core';
import { InViewDirective } from '../../directives/in-view.directive';
import { MatIconModule } from '@angular/material/icon';
import { RouterModule } from '@angular/router';
import { HeaderComponent } from "../header/header.component";

@Component({
  selector: 'app-about-us',
  standalone: true,
  imports: [
    CommonModule, InViewDirective, MatIconModule,
    RouterModule,
    HeaderComponent
  ],
  templateUrl: './about-us.component.html',
  styleUrls: ['./about-us.component.scss']
})
export class AboutUsComponent {
  isBrowser = false;

  constructor(@Inject(PLATFORM_ID) platformId: Object) {
    this.isBrowser = isPlatformBrowser(platformId);
  }

  stats = [
    { label: 'Marketplaces scanned', value: '50+' },
    { label: 'Listings verified', value: '1.2M+' },
    { label: 'Avg. savings per deal', value: '12–28%' },
    { label: 'Response time', value: '< 60s' },
  ];

  steps = [
    { title: 'Scout & Compare', desc: 'Our AI scans multiple marketplaces and compares prices with precision.' },
    { title: 'Validate & Filter', desc: 'Outdated or suspicious listings are filtered out—only valid options remain.' },
    { title: 'Contact & Negotiate', desc: 'The agent reaches out to sellers on your behalf and starts negotiating.' },
    { title: 'Deal & Notify', desc: 'Once the deal is finalized, you get notified instantly. Simple as that.' },
  ];
}