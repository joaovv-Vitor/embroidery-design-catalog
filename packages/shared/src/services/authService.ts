import axios, { type AxiosInstance } from 'axios'

export interface AuthSessionResponse {
  authenticated: boolean
  username: string
  persistent: boolean
  expires_at: string
  session_token: string | null
}

export interface AuthLoginData {
  username: string
  password: string
  rememberDevice: boolean
  deviceName?: string
}

export interface AuthService {
  login(data: AuthLoginData): Promise<AuthSessionResponse>
  current(): Promise<AuthSessionResponse>
  refresh(): Promise<AuthSessionResponse>
  logout(): Promise<void>
  setSessionToken(token: string | null): void
  isUnauthorized(error: unknown): boolean
}

export function createAuthService(api: AxiosInstance): AuthService {
  return {
    async login(data: AuthLoginData): Promise<AuthSessionResponse> {
      return (
        await api.post<AuthSessionResponse>('/auth/login', {
          username: data.username,
          password: data.password,
          remember_device: data.rememberDevice,
          device_name: data.deviceName,
        })
      ).data
    },
    async current(): Promise<AuthSessionResponse> {
      return (await api.get<AuthSessionResponse>('/auth/me')).data
    },
    async refresh(): Promise<AuthSessionResponse> {
      return (await api.post<AuthSessionResponse>('/auth/refresh')).data
    },
    async logout(): Promise<void> {
      await api.post('/auth/logout')
    },
    setSessionToken(token: string | null): void {
      if (token) {
        api.defaults.headers.common.Authorization = `Bearer ${token}`
        return
      }
      delete api.defaults.headers.common.Authorization
    },
    isUnauthorized(error: unknown): boolean {
      return axios.isAxiosError(error) && error.response?.status === 401
    },
  }
}

export function installUnauthorizedInterceptor(
  api: AxiosInstance,
  onUnauthorized: () => void,
): number {
  return api.interceptors.response.use(
    response => response,
    (error: unknown) => {
      if (
        axios.isAxiosError(error)
        && error.response?.status === 401
        && !error.config?.url?.endsWith('/auth/login')
      ) {
        onUnauthorized()
      }
      return Promise.reject(error)
    },
  )
}
