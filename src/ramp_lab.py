import math
import random
import pygame

# -----------------------------
# Ramp Lab: Roll Rescue (Pygame)
# Toddler-friendly: big targets, no fail, click = go, gentle feedback
# -----------------------------

WIDTH, HEIGHT = 1000, 650
FPS = 60

# Colors (calm, high-contrast)
BG = (18, 22, 34)
RAMP = (90, 170, 255)
RAMP_EDGE = (210, 235, 255)
FLOOR = (40, 48, 70)
BALL = (255, 190, 70)
GOAL = (90, 255, 170)
TEXT = (235, 240, 255)

def clamp(x, a, b):
    return max(a, min(b, x))

def vec_add(a, b): return (a[0] + b[0], a[1] + b[1])
def vec_sub(a, b): return (a[0] - b[0], a[1] - b[1])
def vec_mul(a, s): return (a[0] * s, a[1] * s)
def vec_dot(a, b): return a[0]*b[0] + a[1]*b[1]
def vec_len(a): return math.hypot(a[0], a[1])

def closest_point_on_segment(p, a, b):
    """Return closest point to p on segment ab."""
    ab = vec_sub(b, a)
    ab2 = vec_dot(ab, ab)
    if ab2 == 0:
        return a
    t = vec_dot(vec_sub(p, a), ab) / ab2
    t = clamp(t, 0.0, 1.0)
    return vec_add(a, vec_mul(ab, t))

class Particle:
    def __init__(self, pos):
        self.pos = list(pos)
        ang = random.uniform(0, math.tau)
        spd = random.uniform(80, 220)
        self.vel = [math.cos(ang)*spd, math.sin(ang)*spd - 60]
        self.life = random.uniform(0.35, 0.75)
        self.r = random.randint(2, 4)
        self.col = random.choice([(255,255,255), (90,255,170), (255,190,70), (90,170,255)])

    def update(self, dt):
        self.life -= dt
        # gentle gravity
        self.vel[1] += 420 * dt
        self.pos[0] += self.vel[0] * dt
        self.pos[1] += self.vel[1] * dt
        # slight drag
        self.vel[0] *= (1.0 - 1.5*dt)
        self.vel[1] *= (1.0 - 1.0*dt)

    def draw(self, surf):
        if self.life <= 0:
            return
        alpha = int(255 * clamp(self.life / 0.75, 0, 1))
        s = pygame.Surface((self.r*2+2, self.r*2+2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.col, alpha), (self.r+1, self.r+1), self.r)
        surf.blit(s, (self.pos[0]-self.r-1, self.pos[1]-self.r-1))

class RampLab:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Ramp Lab: Roll Rescue")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(None, 36)
        self.big = pygame.font.SysFont(None, 52)

        # World layout
        self.floor_y = int(HEIGHT * 0.80)

        # Ramp as a triangle (A is top, B is bottom-right on floor, C is bottom-left on floor)
        self.ramp_A = (220, 220)
        self.ramp_B = (520, self.floor_y)
        self.ramp_C = (160, self.floor_y)

        # Ramp rolling surface is segment A->B
        self.ramp_p1 = self.ramp_A
        self.ramp_p2 = self.ramp_B

        # Ball
        self.ball_r = 28
        self.ball_start = (self.ramp_A[0] - 10, self.ramp_A[1] - self.ball_r - 4)
        self.ball_pos = list(self.ball_start)
        self.ball_vel = [0.0, 0.0]
        self.ball_active = False

        # Goal zone
        self.goal_rect = pygame.Rect(720, self.floor_y - 52, 180, 52)

        # Feel
        self.gravity = 1200.0          # px/s^2
        self.bounce = 0.10             # low bounce for toddler calm
        self.floor_friction = 0.92     # velocity multiplier per second-ish (handled with dt)
        self.ramp_slide = 0.35         # tangential damp on ramp contact

        self.won = False
        self.particles = []

        # A giant click target: anywhere starts, click again resets after win
        self.hint_timer = 0.0

    def reset(self):
        self.ball_pos = list(self.ball_start)
        self.ball_vel = [0.0, 0.0]
        self.ball_active = False
        self.won = False
        self.particles.clear()

    def spawn_confetti(self, center, count=50):
        for _ in range(count):
            self.particles.append(Particle(center))

    def check_goal(self):
        # Treat ball as circle; check overlap with goal rect
        cx, cy = self.ball_pos
        closest_x = clamp(cx, self.goal_rect.left, self.goal_rect.right)
        closest_y = clamp(cy, self.goal_rect.top, self.goal_rect.bottom)
        dx = cx - closest_x
        dy = cy - closest_y
        return (dx*dx + dy*dy) <= (self.ball_r*self.ball_r)

    def resolve_floor(self):
        # floor collision
        if self.ball_pos[1] + self.ball_r > self.floor_y:
            self.ball_pos[1] = self.floor_y - self.ball_r
            if self.ball_vel[1] > 0:
                self.ball_vel[1] *= -self.bounce
            # friction on floor (only when on floor)
            self.ball_vel[0] *= 0.985

    def resolve_ramp(self):
        # collide ball circle with ramp segment A->B
        p = (self.ball_pos[0], self.ball_pos[1])
        a, b = self.ramp_p1, self.ramp_p2
        q = closest_point_on_segment(p, a, b)
        d = vec_sub(p, q)
        dist = vec_len(d)

        if dist < self.ball_r - 0.5:
            # push out along normal
            if dist == 0:
                n = (0.0, -1.0)
            else:
                n = (d[0]/dist, d[1]/dist)

            penetration = self.ball_r - dist
            self.ball_pos[0] += n[0] * penetration
            self.ball_pos[1] += n[1] * penetration

            # reflect velocity slightly along normal (tiny bounce) + ramp sliding
            v = (self.ball_vel[0], self.ball_vel[1])
            vn = vec_dot(v, n)
            # if moving into the ramp
            if vn < 0:
                v = vec_sub(v, vec_mul(n, (1 + self.bounce) * vn))

            # Add ramp tangential damping (calm rolling feel)
            # tangent is perpendicular to normal
            t = (-n[1], n[0])
            vt = vec_dot(v, t)
            v = vec_sub(v, vec_mul(t, vt * self.ramp_slide))
            self.ball_vel[0], self.ball_vel[1] = v[0], v[1]

    def update(self, dt):
        self.hint_timer += dt

        # particles
        for p in self.particles[:]:
            p.update(dt)
            if p.life <= 0:
                self.particles.remove(p)

        if not self.ball_active or self.won:
            return

        # basic gravity
        self.ball_vel[1] += self.gravity * dt

        # integrate
        self.ball_pos[0] += self.ball_vel[0] * dt
        self.ball_pos[1] += self.ball_vel[1] * dt

        # collisions
        self.resolve_ramp()
        self.resolve_floor()

        # if on floor, apply gentle damping so it eventually rests
        if abs(self.ball_pos[1] - (self.floor_y - self.ball_r)) < 1.0:
            self.ball_vel[0] *= (0.2 ** dt)  # exponential-ish
            if abs(self.ball_vel[0]) < 6:
                self.ball_vel[0] = 0

        # goal check
        if self.check_goal():
            self.won = True
            self.ball_active = False
            self.spawn_confetti((self.goal_rect.centerx, self.goal_rect.centery), count=70)

    def draw_ramp(self):
        pygame.draw.polygon(self.screen, RAMP, [self.ramp_A, self.ramp_B, self.ramp_C])
        pygame.draw.line(self.screen, RAMP_EDGE, self.ramp_A, self.ramp_B, 6)

    def draw_floor(self):
        pygame.draw.rect(self.screen, FLOOR, (0, self.floor_y, WIDTH, HEIGHT - self.floor_y))

    def draw_goal(self):
        # soft glow
        glow = pygame.Surface((self.goal_rect.width+30, self.goal_rect.height+30), pygame.SRCALPHA)
        pygame.draw.rect(glow, (*GOAL, 70), glow.get_rect(), border_radius=18)
        self.screen.blit(glow, (self.goal_rect.x-15, self.goal_rect.y-15))

        pygame.draw.rect(self.screen, GOAL, self.goal_rect, border_radius=14)
        label = self.font.render("CHARGE!", True, (10, 40, 30))
        self.screen.blit(label, (self.goal_rect.centerx - label.get_width()//2,
                                 self.goal_rect.centery - label.get_height()//2))

    def draw_ball(self):
        pygame.draw.circle(self.screen, BALL, (int(self.ball_pos[0]), int(self.ball_pos[1])), self.ball_r)
        # tiny highlight for "toy" feel
        pygame.draw.circle(self.screen, (255, 240, 210),
                           (int(self.ball_pos[0]-10), int(self.ball_pos[1]-10)), 8)

    def draw_ui(self):
        if not self.won:
            msg = "CLICK anywhere to roll!"
        else:
            msg = "YAY! CLICK to do it again!"

        # big friendly prompt
        prompt = self.big.render(msg, True, TEXT)
        self.screen.blit(prompt, (WIDTH//2 - prompt.get_width()//2, 26))

        # subtle helper hint after a few seconds idle
        if not self.ball_active and not self.won and self.hint_timer > 3.0:
            small = self.font.render("Try it again and again 😊", True, (180, 190, 210))
            self.screen.blit(small, (WIDTH//2 - small.get_width()//2, 86))

    def draw(self):
        self.screen.fill(BG)
        self.draw_floor()
        self.draw_ramp()
        self.draw_goal()
        self.draw_ball()

        for p in self.particles:
            p.draw(self.screen)

        self.draw_ui()
        pygame.display.flip()

    def on_click(self):
        self.hint_timer = 0.0
        if self.won:
            self.reset()
            return
        if not self.ball_active:
            # Start with a tiny nudge right so it feels responsive
            self.ball_active = True
            self.ball_vel[0] = 120.0
            self.ball_vel[1] = 0.0

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    self.on_click()
                elif event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.on_click()

            self.update(dt)
            self.draw()

        pygame.quit()

if __name__ == "__main__":
    RampLab().run()