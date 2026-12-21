#define UNICODE
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <commctrl.h>
#include <strsafe.h>
static HWND dialog, header, meter, detail, cancel;
static HFONT font, bold;
static BOOL cancelled, checking;
static HINSTANCE module;
static int dpi=96;
static int px(int n){return MulDiv(n,dpi,96);}
static LRESULT CALLBACK handler(HWND w,UINT m,WPARAM a,LPARAM b){
 if(m==WM_CLOSE || (m==WM_COMMAND && LOWORD(a)==42)){
    if(!checking && !cancelled){
        cancelled=TRUE;EnableWindow(cancel,FALSE);
        SetWindowTextW(header,L"Cancelling safely...");
        SetWindowTextW(detail,L"Waiting for the current operation to stop.");
    }
    return 0;
 }
 return DefWindowProcW(w,m,a,b);
}
static HWND child(const WCHAR *cls,const WCHAR *s,DWORD style,int x,int y,int width,int h,int id){
 HWND obj=CreateWindowExW(0,cls,s,WS_CHILD|WS_VISIBLE|style,px(x),px(y),px(width),px(h),dialog,(HMENU)(INT_PTR)id,module,NULL);
 SendMessageW(obj,WM_SETFONT,(WPARAM)font,TRUE);
 return obj;
}
BOOL WINAPI DllMain(HINSTANCE dll,DWORD reason,LPVOID unused){
 (void)unused;
 if(reason==DLL_PROCESS_ATTACH)module=dll;
 return TRUE;
}
__declspec(dllexport) int BeginProgress(void){
 INITCOMMONCONTROLSEX init={sizeof(init),ICC_PROGRESS_CLASS};
 if(!InitCommonControlsEx(&init))return 0;
 const WCHAR *cls=L"PersianDeIDModelTransfer";
 WNDCLASSW wc={0};
 wc.lpfnWndProc=handler;wc.lpszClassName=cls;wc.hInstance=module;
 wc.hIcon=LoadIconW(module,MAKEINTRESOURCEW(1));
 wc.hCursor=LoadCursorW(NULL,IDC_ARROW);wc.hbrBackground=(HBRUSH)(COLOR_BTNFACE+1);
 if(!RegisterClassW(&wc))return 0;
 HDC dc=GetDC(NULL);dpi=GetDeviceCaps(dc,LOGPIXELSY);ReleaseDC(NULL,dc);
 int width=px(554),height=px(245);
 dialog=CreateWindowExW(WS_EX_APPWINDOW,cls,L"PersianDeID Studio   /   AI Setup",WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX,
    (GetSystemMetrics(SM_CXSCREEN)-width)/2,(GetSystemMetrics(SM_CYSCREEN)-height)/2,width,height,NULL,NULL,module,NULL);
 if(!dialog)return 0;
 font=CreateFontW(-px(16),0,0,0,400,0,0,0,DEFAULT_CHARSET,0,0,0,0,L"Segoe UI");
 bold=CreateFontW(-px(21),0,0,0,600,0,0,0,DEFAULT_CHARSET,0,0,0,0,L"Segoe UI");
 header=child(L"STATIC",L"Preparing AI models",0,22,18,494,32,1);
 SendMessageW(header,WM_SETFONT,(WPARAM)bold,TRUE);
 meter=child(PROGRESS_CLASSW,L"",PBS_SMOOTH,22,62,490,18,2);
 SendMessageW(meter,PBM_SETRANGE32,0,1000);
 detail=child(L"STATIC",L"Checking files...",0,22,95,490,40,3);
 cancel=child(L"BUTTON",L"Cancel",BS_PUSHBUTTON,401,147,111,33,42);
 ShowWindow(dialog,SW_SHOW);SetForegroundWindow(dialog);UpdateWindow(dialog);
 return header && meter && detail && cancel;
}
__declspec(dllexport) int PollProgress(const WCHAR *title,const WCHAR *text,int progress,int lock){
 MSG msg;
 while(PeekMessageW(&msg,NULL,0,0,PM_REMOVE)){
   TranslateMessage(&msg);DispatchMessageW(&msg);
 }
 if(cancelled)return 1;
 if(title){
   if(lock){checking=TRUE;EnableWindow(cancel,FALSE);}
   SetWindowTextW(header,title);SetWindowTextW(detail,text);
   SendMessageW(meter,PBM_SETPOS,(WPARAM)progress,0);
 }
 return 0;
}
__declspec(dllexport) void EndProgress(void){
 if(dialog)DestroyWindow(dialog);
 if(font)DeleteObject(font);
 if(bold)DeleteObject(bold);
}
