import { HttpClient, HttpHeaders } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { ConversationService } from './conversation.service';
import { Observable, of, map } from 'rxjs';
import { ChatResponse, ChatRequest } from '../models/chat-model';
import { environment } from '../../environments/environment';

@Injectable({ providedIn: 'root' })
export class ChatService {
  private _http = inject(HttpClient);
  private _conversations = inject(ConversationService);
  private readonly _baseApiUrl = environment.apiUrl;

  sendMessage(message: string): Observable<ChatResponse | null> {
    this._conversations.ensure();
    const conversation_id = this._conversations.id;
    if (!conversation_id) return of(null);

    const body: ChatRequest = { message, conversation_id };
    const headers = new HttpHeaders({ 'X-Skip-Loading': '1' });

    return this._http.post<ChatResponse>(`${this._baseApiUrl}v1/agent-chat/message/`, body, { headers })
      .pipe(map(res => {
        if (res.conversation_id !== this._conversations.id) {
          this._conversations.id = res.conversation_id;
        }
        return res;
      }));
  }
}