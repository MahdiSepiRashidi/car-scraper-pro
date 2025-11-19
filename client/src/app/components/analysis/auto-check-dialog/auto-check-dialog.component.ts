import { Component, inject } from '@angular/core';
import { MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { Router } from '@angular/router';

@Component({
  selector: 'app-auto-check-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule],
  templateUrl: './auto-check-dialog.component.html',
  styleUrls: ['./auto-check-dialog.component.scss'],
})
export class AutoCheckDialogComponent {
  private router = inject(Router);
  private dialogRef = inject(MatDialogRef<AutoCheckDialogComponent>);

  navigateToDeals(): void {
    this.dialogRef.close();
    this.router.navigate(['/analysis'], { queryParams: { tab: 'deals' } });
  }
}
