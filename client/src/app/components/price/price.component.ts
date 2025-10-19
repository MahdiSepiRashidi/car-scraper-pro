import { Component, EventEmitter, Output } from '@angular/core';
import { CommonModule, CurrencyPipe, NgFor, NgClass } from '@angular/common';
import { HeaderComponent } from "../header/header.component";

type PlanId = 'starter' | 'pro' | 'max';

interface Plan {
  id: PlanId;
  name: string;
  tokens: number;
  priceOMR: number;
  highlight?: boolean;
  features: { icon: string; text: string }[];
  ctaLabel?: string;
}

@Component({
  selector: 'app-price',
  standalone: true,
  imports: [CommonModule, NgFor, HeaderComponent],
  templateUrl: './price.component.html',
  styleUrls: ['./price.component.scss']
})
export class PriceComponent {
  @Output() purchase = new EventEmitter<Plan>();

  plans: Plan[] = [
    {
      id: 'starter',
      name: 'Starter',
      tokens: 2000,
      priceOMR: 1,
      features: [
        { icon: 'bolt', text: '5 AI analysis per day' },
        { icon: 'tune', text: 'Advanced search filters' },
        { icon: 'mail', text: '2 Email/Push search alerts' },
        { icon: 'tag', text: '1-day Featured label for listing' },
      ],
      ctaLabel: 'Buy 2,000 tokens'
    },
    {
      id: 'pro',
      name: 'Pro',
      tokens: 5000,
      priceOMR: 2,
      highlight: true,
      features: [
        { icon: 'bolt', text: '15 AI analysis per day' },
        { icon: 'rocket', text: 'Priority listing in (Boost)' },
        { icon: 'chart', text: 'Price analysis 8 trends' },
        { icon: 'mail', text: '5 Email/Push search alerts' },
        { icon: 'tag', text: '3-day Featured label for listing' },
      ],
      ctaLabel: 'Buy 5,000 tokens'
    },
    {
      id: 'max',
      name: 'Max',
      tokens: 12000,
      priceOMR: 3,
      features: [
        { icon: 'bolt', text: 'Unlimited AI analysis all day' },
        { icon: 'rocket', text: 'Permanent Boost for listing' },
        { icon: 'medal', text: '7-day Featured Gold bar' },
        { icon: 'radar', text: 'Real-time market insights' },
        { icon: 'mail', text: '10 Email/Push search alerts' },
        { icon: 'refund', text: 'Token refund on ad cancelation' },
      ],
      ctaLabel: 'Buy 12,000 tokens'
    }
  ];

  iconPath(name: string): string {
    switch (name) {
      case 'bolt': return '#ico-bolt';
      case 'tune': return '#ico-tune';
      case 'mail': return '#ico-mail';
      case 'tag': return '#ico-tag';
      case 'rocket': return '#ico-rocket';
      case 'chart': return '#ico-chart';
      case 'medal': return '#ico-medal';
      case 'radar': return '#ico-radar';
      case 'refund': return '#ico-refund';
      default: return '#ico-bolt';
    }
  }

  buy(p: Plan) {
    this.purchase.emit(p);
    console.log('BUY', p);
  }
}