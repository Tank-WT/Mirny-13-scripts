# uncompyle6 version 3.9.3
# Python bytecode version base 2.7 (62211)
# Decompiled from: Python 3.14.8 (tags/v3.14.8:8e6e75d, Sep 30 2026, 18:19:33) [MSC v.1944 64 bit (AMD64)]
# Embedded file name: /home/user/workspace/source/uploads/physics.py
import math, weakref
try:
    import BigWorld, Math
except Exception:
    BigWorld = None
    Math = None

try:
    import Vehicle as VehicleModule
    from gui.mods.offhangar.utils import override
except Exception:
    VehicleModule = None
    override = None

try:
    import AreaDestructibles, DestructiblesCache
except Exception:
    AreaDestructibles = None
    DestructiblesCache = None

try:
    from gui.mods.offhangar import diag as _diag
except Exception:
    _diag = None

try:
    from gui.mods.offhangar import compat as _compat
except Exception:
    _compat = None

try:
    from gui.mods.offhangar import destructibles as _destr
except Exception:
    _destr = None
    if _diag is not None:
        _diag.exception('physics: import destructibles')

_TICK_PERIOD = 0.033
_FORWARD_SPEED_DEFAULT = 12.0
_BACKWARD_SPEED_DEFAULT = 6.0
_ROTATION_SPEED_DEFAULT = 2.0
_HULL_ROTATION_FACTOR = 1.5
_HALF_LENGTH_DEFAULT = 3.3
_HALF_WIDTH_DEFAULT = 1.8
_HALF_TRACK_BASE_DEFAULT = 1.6
_HEIGHT_SMOOTH_RATE = 35.0
_HEIGHT_DOWN_SMOOTH_RATE = 35.0
_TILT_SMOOTH_RATE = 25.0
_TILT_SNAP_DISTANCE = 0.45
_MAX_TILT_ANGLE = 1.25
_COLLISION_HEIGHT_OFFSET = 2.5
_COLLISION_SKIN = 0.15
_COLLISION_SIDE_FACTOR = 0.9
_TRACK_SCROLL_SCALE = 1.0
_TRACK_SCROLL_DIRECTION = 1.0
_TRACK_SCROLL_WRAP = 1000.0
_GROUND_OFFSET = 0.03
_SUSPENSION_MAX_LIFT = 1.2
_SUSPENSION_MAX_DROP = 0.8
_GROUND_SNAP_DISTANCE = 0.35
_GROUND_RAY_STEPS = (
 (2.5, 25.0),
 (6.0, 60.0),
 (12.0, 150.0))
_MAX_CLIMB_ANGLE = math.radians(60.0)
_MAX_CLIMB_ANGLE_MIN_HEIGHT = 0.05
_FORWARD_ACCEL = 8.0
_FORWARD_DECEL = 14.0
_BACKWARD_ACCEL = 6.0
_COAST_DECEL = 3.0
_ROTATION_ACCEL = 12.0
_SUSPENSION_VERTICAL_SPEED = 4.0
_ENGINE_IDLE_RPM_REL = 0.18
_ENGINE_MAX_RPM_REL = 1.0
_ENGINE_RPM_SMOOTH_RATE = 3.0
_ENGINE_ROTATION_RPM_BOOST = 0.35
_DIAG_PERIOD_TICKS = 30
_diag_counter = 0
_RAM_DESTRUCTIBLE_CHECK_INTERVAL = 0.1
_RAM_MIN_SPEED = 0.5
_RAM_OBJECT_RADIUS = 2.0
_ram_broken = set()
_GRAVITY = 22.0
_MAX_FALL_SPEED = 40.0
_GROUND_CONTACT_GAP = 0.07
_BUSH_FILENAME_MARKERS = ('shrubs', 'bush')

class _SpeedValueWrapper(object):
    __slots__ = ('value', )

    def __init__(self, vec4):
        self.value = vec4
        return


_removedMProv = {}

def battle_period_active():
    """True when the offline arena is in the BATTLE period (or there is no period info). PREBATTLE/AFTERBATTLE freeze controls."""
    try:
        player = BigWorld.player()
        arena = getattr(player, 'arena', None)
        if arena is None or not getattr(player, 'isOffline', False):
            return True
        from constants import ARENA_PERIOD
        return arena.period == ARENA_PERIOD.BATTLE
    except Exception:
        return True

    return


_deadIds = set()
_deathMatrix = {}
_wreckHulls = {}
_vstate = {}
_VSTATE_ORDER = {'ALIVE': 0, 'DYING': 1, 'WRECK': 2, 'FINALIZED': 3}
_lifeLogged = {'n': 0}

def _team_of(body_id):
    try:
        info = BigWorld.player().arena.vehicles.get(body_id)
        if info:
            return info.get('team')
        return
    except Exception:
        return

    return


def _entity_pos(body_id):
    try:
        ent = BigWorld.entity(body_id)
        if ent is None:
            return
        p = ent.position
        return (round(p[0], 1), round(p[1], 1), round(p[2], 1))
    except Exception:
        return

    return


def _body_pos(body_id):
    body = world.bodies.get(body_id)
    if body is None:
        return
    else:
        return (
         round(body.x, 1), round(body.y, 1), round(body.z, 1))


def life_log(tag, body_id, why, **extra):
    """[34] vehicle lifecycle line: id, team, alive/dead, entity position, physics position (+ whatever the caller adds). Lifecycle events are few
    per vehicle (create / add / death / refresh / wreck / remove), so no rate limit beyond a generous cap."""
    if _diag is None or _lifeLogged['n'] > 600:
        return
    _lifeLogged['n'] += 1
    alive = None
    try:
        ent = BigWorld.entity(body_id)
        alive = ent.isAlive() if ent is not None else None
    except Exception:
        pass

    parts = (' ').join('%s=%s' % (k, extra[k]) for k in sorted(extra))
    _diag.log('[34] %s id=%s team=%s alive=%s state=%s entityPos=%s physicsPos=%s reason=%s %s', tag, body_id, _team_of(body_id), alive, _vstate.get(body_id), _entity_pos(body_id), _body_pos(body_id), why, parts)
    return


def set_vstate(body_id, new, why=''):
    """[37] VEHICLE STATE: ALIVE -> DYING -> WRECK -> FINALIZED. A vehicle never goes back; an attempt is logged as a violation and ignored."""
    old = _vstate.get(body_id)
    if old == new:
        return True
    else:
        if old is not None and _VSTATE_ORDER[new] < _VSTATE_ORDER[old]:
            if _diag is not None:
                _diag.log('[37] VEHICLE STATE VIOLATION id=%s: %s -> %s refused (%s); caller: %s', body_id, old, new, why, _caller_path())
            return False
        _vstate[body_id] = new
        if _diag is not None and _lifeLogged['n'] <= 600:
            _diag.log('[37] VEHICLE STATE id=%s team=%s: %s -> %s (%s)', body_id, _team_of(body_id), old, new, why)
        return True


def note_wreck(body_id, modelPos):
    """Called by wreck.py when the destroyed model has been placed."""
    set_vstate(body_id, 'WRECK', 'destroyed model placed at %s' % (modelPos,))
    return


def _caller_path(depth=4):
    import traceback
    frames = traceback.extract_stack()[:-2][-depth:]
    return (' <- ').join('%s:%d %s' % (f[0].replace('\\', '/').split('/')[-1], f[1], f[2]) for f in reversed(frames))


def wreck_matrix(body_id):
    """Matrix provider for the destroyed model of a vehicle: the player's own provider, or - for bots, which have none - a Matrix kept at the
    place the hull died. Without it the new compound model made by CompoundAppearance.__onModelsRefresh is bound to the (never fed) entity
    filter and the wreck / destruction effects appear at the vehicle's creation (spawn) point."""
    stored = _deathMatrix.get(body_id)
    if stored is not None:
        return stored
    else:
        prov = get_mprov(body_id)
        if prov is not None:
            return prov
        body = world.bodies.get(body_id)
        if body is None or Math is None:
            return
        dm = getattr(body, 'deathMatrix', None)
        if dm is None:
            dm = body.deathMatrix = Math.Matrix()
        _write_matrix(dm, body)
        return dm


def _write_matrix(m, body):
    try:
        m.setRotateYPR((body.yaw, body.pitch, body.roll))
    except Exception:
        pass

    m.translation = Math.Vector3(body.x, body.y, body.z)
    return


def captureDeathMatrix(bodyID):
    stored = _deathMatrix.get(bodyID)
    body = world.bodies.get(bodyID)
    if stored is None and body is not None and Math is not None:
        stored = _deathMatrix[bodyID] = Math.Matrix()
        _write_matrix(stored, body)
    return stored


def get_mprov(body_id):
    body = world.bodies.get(body_id)
    if body is not None and body.mProv is not None:
        return body.mProv
    else:
        return _removedMProv.get(body_id)


_collide_fn = [
 None]
_collide_errors = [0]
_collide_shape_logged = [0]
_collide_none_logged = [0]

def collide_dynamic_static(spaceID, start, end, flags, ignoreID, partIdx=-1, extra=0):
    """Static + dynamic segment test. 1.44 exposed it as BigWorld.collideDynamicStatic; 1.21 names it
    BigWorld.wg_collideDynamicStatic (same arguments, hit[0] is the hit point Vector3, hit[1] = dynamic hit flag).
    Errors are not swallowed here: callers keep their own handling, the first ones are logged."""
    fn = _collide_fn[0]
    if fn is None:
        fn = getattr(BigWorld, 'wg_collideDynamicStatic', None)
        name = 'wg_collideDynamicStatic'
        if fn is None:
            fn = getattr(BigWorld, 'collideDynamicStatic', None)
            name = 'collideDynamicStatic'
        if fn is None:
            if _diag is not None and _collide_errors[0] < 1:
                _diag.log('[15] physics: neither BigWorld.wg_collideDynamicStatic nor BigWorld.collideDynamicStatic exists')
            _collide_errors[0] += 1
            raise AttributeError('BigWorld has no collideDynamicStatic API')
        _collide_fn[0] = fn
        if _diag is not None:
            _diag.log('[15] physics: ground/collision API = BigWorld.%s', name)
    try:
        res = fn(spaceID, start, end, flags, ignoreID, partIdx, extra)
        if _diag is not None and _collide_shape_logged[0] < 2:
            if res is not None:
                _collide_shape_logged[0] += 1
                _diag.log('[15] physics: first hit shape: type=%s len=%s [0]=%s %r', type(res).__name__, len(res) if hasattr(res, '__len__') else '-', type(res[0]).__name__, res[0])
            elif _collide_none_logged[0] < 2:
                _collide_none_logged[0] += 1
                _diag.log('[15] physics: collide returned None (space=%s start=%s end=%s flags=%s ignore=%s)', spaceID, start, end, flags, ignoreID)
        return res
    except Exception:
        _collide_errors[0] += 1
        if _diag is not None and _collide_errors[0] <= 3:
            _diag.exception('physics.collide_dynamic_static')
        raise

    return


def _crash_log(msg):
    text = ('offhangar_physics: {}').format(msg)
    try:
        BigWorld.LOG_ERROR(text)
        return
    except Exception:
        pass

    try:
        BigWorld.logInfo(text)
        return
    except Exception:
        pass

    try:
        import logging
        logging.getLogger('offhangar.physics').error(text)
        return
    except Exception:
        pass

    try:
        print text
    except Exception:
        pass

    return


_tickCallbackID = None

class _FakeDataLink(object):
    __slots__ = ('_getter', )

    def __init__(self, getter):
        self._getter = getter
        return

    def __call__(self):
        return self._getter()

    def get(self):
        return self._getter()

    @property
    def value(self):
        return self._getter()


class Body(object):

    def __init__(self, body_id, position, yaw, mProv, vehicleRef, halfLength, halfWidth, halfTrackBase, fwdSpeed, bckwdSpeed, rotationSpeed):
        self.id = body_id
        self.x, self.y, self.z = float(position[0]), float(position[1]), float(position[2])
        self.yaw = float(yaw)
        self.pitch = 0.0
        self.roll = 0.0
        self.halfLength = float(halfLength)
        self.halfWidth = float(halfWidth)
        self.halfTrackBase = float(halfTrackBase)
        self.fwdSpeed = float(fwdSpeed)
        self.bckwdSpeed = float(bckwdSpeed)
        self.rotationSpeed = float(rotationSpeed)
        self.scrollLeft = 0.0
        self.scrollRight = 0.0
        self.mProv = mProv
        self.vehicleRef = vehicleRef
        self.forward = 0
        self.rotation = 0
        self.trackControllerActivated = False
        self.groundY = float(position[1])
        self.cornerHeights = [float(position[1])] * 4
        self.centerHeight = float(position[1])
        self.currentSpeed = 0.0
        self.currentRotationSpeed = 0.0
        self.currentRpmRel = _ENGINE_IDLE_RPM_REL
        self.engineStarted = False
        self._diagCapabilitiesLogged = False
        self._diagEngineLogged = False
        self.mass = 30000.0
        self.ramDestructibleCheckTime = 0.0
        self.vy = 0.0
        self.isGrounded = True
        return


class _World(object):

    def __init__(self):
        self.bodies = {}
        self.controlled_body_id = 0
        return

    def get_body(self, body_id):
        return self.bodies.get(body_id)


world = _World()
_installed = False

def install():
    global _installed
    if _installed:
        return
    else:
        _installed = True
        if VehicleModule is None or override is None:
            return
        try:

            @override(VehicleModule.Vehicle, 'notifyInputKeysDown')
            def physics_Vehicle_notifyInputKeysDown(baseFunc, baseSelf, movementDir, rotationDir, handbrakeFired=False):
                try:
                    player = BigWorld.player() if BigWorld is not None else None
                    if player is not None and getattr(player, 'isOffline', False):
                        if baseSelf.id == getattr(player, 'playerVehicleID', 0) and baseSelf.isAlive():
                            set_control(baseSelf.id, forward=movementDir, rotation=rotationDir)
                            try:
                                appearance = getattr(baseSelf, 'appearance', None)
                                engineState = getattr(appearance, 'detailedEngineState', None) if appearance is not None else None
                                if engineState is not None:
                                    engineState.throttle = movementDir or rotationDir
                            except Exception:
                                pass

                            return
                except Exception:
                    pass

                return baseFunc(baseSelf, movementDir, rotationDir, handbrakeFired)

        except Exception:
            pass

        return


def start():
    stop()
    _ram_broken.clear()
    _tick()
    return


def stop():
    global _tickCallbackID
    if _tickCallbackID is not None and BigWorld is not None:
        try:
            BigWorld.cancelCallback(_tickCallbackID)
        except Exception:
            pass

    _tickCallbackID = None
    return


def clear_bodies():
    stop()
    world.bodies.clear()
    _removedMProv.clear()
    _destrCache.clear()
    _deadIds.clear()
    _deathMatrix.clear()
    _wreckHulls.clear()
    for _vid in list(_vstate.keys()):
        _vstate[_vid] = 'FINALIZED'

    _vstate.clear()
    if _destr is not None:
        _destr.reset()
    _destrRetry.clear()
    world.controlled_body_id = 0
    _ram_broken.clear()
    return


def set_height_getter(callback):
    return


def _clamp(value, lo, hi):
    if value < lo:
        return lo
    if value > hi:
        return hi
    return value


try:
    _OFFHANGAR_STRING_TYPES = (
     str, unicode)
except Exception:
    _OFFHANGAR_STRING_TYPES = (
     str,)

def _offhangar_as_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default

    return


def _offhangar_get_field(obj, name, default=None):
    if obj is None:
        return default
    else:
        getter = getattr(obj, 'get', None)
        if callable(getter):
            try:
                return getter(name, default)
            except Exception:
                pass

        return getattr(obj, name, default)


def _offhangar_get_path(obj, path, default=None):
    cur = obj
    for part in path.split('.'):
        cur = _offhangar_get_field(cur, part, None)
        if cur is None:
            return default

    if cur is None:
        return default
    else:
        return cur


def _offhangar_first_path(obj, paths, default=None):
    for path in paths:
        value = _offhangar_get_path(obj, path, None)
        if value is not None:
            return value

    return default


def _offhangar_to_sequence(value):
    if value is None:
        return
    else:
        if isinstance(value, (list, tuple)):
            return value
        if isinstance(value, _OFFHANGAR_STRING_TYPES):
            return value.replace(',', ' ').split()
        if isinstance(value, dict):
            return (value,)
        try:
            return tuple(value)
        except Exception:
            return (
             value,)

        return


def _offhangar_norm_rotation(value):
    seq = _offhangar_to_sequence(value)
    if seq is not None:
        if not len(seq):
            return 0.0
        value = seq[0]
    v = abs(_offhangar_as_float(value, 0.0))
    if v > 3.2:
        v = math.radians(v)
    return v


def _read_vehicle_config(veh):
    fwd = _FORWARD_SPEED_DEFAULT
    bckwd = _BACKWARD_SPEED_DEFAULT
    rot = _ROTATION_SPEED_DEFAULT
    halfLength = _HALF_LENGTH_DEFAULT
    halfWidth = _HALF_WIDTH_DEFAULT
    halfTrackBase = _HALF_TRACK_BASE_DEFAULT
    mass = 30000.0
    td = getattr(veh, 'typeDescriptor', None) if veh is not None else None
    if td is None:
        return {'fwdSpeed': fwd, 
           'bckwdSpeed': bckwd, 
           'rotationSpeed': rot, 
           'halfLength': halfLength, 
           'halfWidth': halfWidth, 
           'halfTrackBase': halfTrackBase, 
           'mass': mass}
    else:
        speedLimits = _offhangar_first_path(td, ('physics.speedLimits', 'type.physics.speedLimits',
                                                 'vehiclePhysics.speedLimits', 'speedLimits',
                                                 'type.speedLimits'), None)
        speedSeq = _offhangar_to_sequence(speedLimits)
        if speedSeq is not None and len(speedSeq) > 0:
            rawFwd = abs(_offhangar_as_float(speedSeq[0], 0.0))
            rawBckwd = rawFwd * 0.5
            if len(speedSeq) >= 2:
                rawBckwd = abs(_offhangar_as_float(speedSeq[1], 0.0))
            if rawFwd > 24.0 or rawBckwd > 12.0:
                rawFwd /= 3.6
                rawBckwd /= 3.6
            fwd = rawFwd
            bckwd = rawBckwd
        rawRot = _offhangar_first_path(td, ('chassis.rotationSpeed', 'chassis.rotationSpeedLimit',
                                            'physics.rotationSpeed', 'physics.rotationSpeedLimit',
                                            'type.chassis.rotationSpeed', 'type.chassis.rotationSpeedLimit',
                                            'type.physics.rotationSpeed', 'type.physics.rotationSpeedLimit',
                                            'rotationSpeed', 'rotationSpeedLimit'), None)
        if rawRot is not None:
            rot = _offhangar_norm_rotation(rawRot)
        rawMass = _offhangar_first_path(td, ('physics.weight', 'type.physics.weight',
                                             'chassis.weight', 'type.chassis.weight',
                                             'weight'), None)
        if rawMass is not None:
            mass = abs(_offhangar_as_float(rawMass, mass))
        enginePower = _offhangar_as_float(_offhangar_first_path(td, ('engine.power', ), 0.0), 0.0)
        point = _offhangar_first_path(td, ('chassis.topRightCarryingPoint', 'type.chassis.topRightCarryingPoint'), None)
        if point is not None:
            try:
                pointSeq = _offhangar_to_sequence(point)
                if pointSeq is not None and len(pointSeq) > 0:
                    halfTrackBase = abs(_offhangar_as_float(pointSeq[0], halfTrackBase))
            except Exception:
                pass

        for attrPath in ('collisionBoundingBox', 'hull.collisionBoundingBox', 'hull.boundingBox'):
            box = _offhangar_first_path(td, (
             attrPath,
             'type.' + attrPath), None)
            if box is None:
                continue
            try:
                boxSeq = _offhangar_to_sequence(box)
                if boxSeq is None or len(boxSeq) < 2:
                    continue
                minV, maxV = boxSeq[0], boxSeq[1]
                minSeq = _offhangar_to_sequence(minV)
                maxSeq = _offhangar_to_sequence(maxV)
                if minSeq is None or maxSeq is None or len(minSeq) < 3 or len(maxSeq) < 3:
                    continue
                halfLength = abs(_offhangar_as_float(maxSeq[2], 0.0) - _offhangar_as_float(minSeq[2], 0.0)) * 0.5
                halfWidth = abs(_offhangar_as_float(maxSeq[0], 0.0) - _offhangar_as_float(minSeq[0], 0.0)) * 0.5
                if halfLength > 0.1 and halfWidth > 0.1:
                    break
            except Exception:
                continue

        if fwd <= 0.01:
            fwd = _FORWARD_SPEED_DEFAULT
        if bckwd <= 0.01:
            bckwd = _BACKWARD_SPEED_DEFAULT
        if rot <= 0.01:
            rot = _ROTATION_SPEED_DEFAULT
        if halfLength <= 0.1:
            halfLength = _HALF_LENGTH_DEFAULT
        if halfWidth <= 0.1:
            halfWidth = _HALF_WIDTH_DEFAULT
        if halfTrackBase <= 0.1:
            halfTrackBase = halfWidth * 0.85 if halfWidth > 0.1 else _HALF_TRACK_BASE_DEFAULT
        if mass <= 0.01:
            mass = 30000.0
        minPlaneNormalY = None
        try:
            minPlaneNormalY = float(veh.typeDescriptor.physics['minPlaneNormalY'])
        except Exception:
            minPlaneNormalY = None

        return {'minPlaneNormalY': minPlaneNormalY, 
           'fwdSpeed': fwd, 
           'bckwdSpeed': bckwd, 
           'rotationSpeed': rot, 
           'halfLength': halfLength, 
           'halfWidth': halfWidth, 
           'halfTrackBase': halfTrackBase, 
           'mass': mass, 
           'enginePower': enginePower}


def _respawn_refused(body_id, position):
    team = None
    try:
        info = BigWorld.player().arena.vehicles.get(body_id)
        team = info.get('team') if info else None
    except Exception:
        pass

    if _diag is not None:
        _diag.log('[33] RESPAWN refused: add_vehicle for destroyed vehicle %s (team %s) at %s; reason: the vehicle was already destroyed; caller: %s', body_id, team, tuple(round(float(c), 1) for c in position), _caller_path())
    life_log('VEHICLE RESPAWN ATTEMPT', body_id, 'add_vehicle for a destroyed vehicle (refused)', requested=tuple(round(float(c), 1) for c in position), caller=_caller_path(6))
    return


def add_vehicle(body_id, entity_id=0, position=(0.0, 10.0, 0.0), yaw=0.0, mProv=None, halfLength=None, halfWidth=None, halfTrackBase=None, fwdSpeed=None, bckwdSpeed=None, rotationSpeed=None, becomeControlled=True, **kwargs):
    vehicleRef = None
    veh = None
    if BigWorld is not None:
        try:
            veh = BigWorld.entity(body_id)
            if veh is not None:
                vehicleRef = weakref.ref(veh)
        except Exception:
            vehicleRef = None
            veh = None

    if body_id in _deadIds:
        _respawn_refused(body_id, position)
        return
    else:
        corrected_position = position
        _dbg_ground = None
        if BigWorld is not None and Math is not None:
            try:
                player = BigWorld.player()
                spaceID = getattr(player, 'spaceID', None)
                if spaceID is not None:
                    x = float(position[0])
                    y = float(position[1])
                    z = float(position[2])
                    hit = None
                    for raise_val, depth_val in ((20.0, 100.0), (200.0, 500.0), (1500.0, 2500.0)):
                        try:
                            hit = _cast_ground(spaceID, x, z, y + raise_val, y - depth_val, body_id)
                        except Exception:
                            hit = None

                        if hit is not None:
                            break

                    if hit is None:
                        try:
                            hit = _cast_ground(spaceID, x, z, 3000.0, -3000.0, body_id)
                        except Exception:
                            hit = None

                    if hit is not None:
                        ground_y = float(hit[0].y)
                        _dbg_ground = ground_y
                        if abs(y - ground_y) > 2.0:
                            new_y = ground_y + 1.2
                            corrected_position = (x, new_y, z)
                            try:
                                if veh is not None:
                                    veh.position = Math.Vector3(x, new_y, z)
                                if player is not None and getattr(player, 'playerVehicleID', 0) == body_id:
                                    player.position = Math.Vector3(x, new_y, z)
                            except Exception:
                                pass

                            _crash_log(('add_vehicle: corrected Y from {:.2f} to {:.2f} for body {}').format(y, new_y, body_id))
            except Exception:
                pass

        if _diag is not None:
            _diag.log('[15] add_vehicle id=%s requested=%s ground_found=%s final=%s (became controlled=%s)', body_id, tuple(position), _dbg_ground, tuple(corrected_position), becomeControlled)
        cfg = _read_vehicle_config(veh)
        if halfLength is None:
            halfLength = cfg['halfLength']
        if halfWidth is None:
            halfWidth = cfg['halfWidth']
        if halfTrackBase is None:
            halfTrackBase = cfg['halfTrackBase']
        if fwdSpeed is None:
            fwdSpeed = cfg['fwdSpeed']
        if bckwdSpeed is None:
            bckwdSpeed = cfg['bckwdSpeed']
        if rotationSpeed is None:
            rotationSpeed = cfg['rotationSpeed'] * _HULL_ROTATION_FACTOR
        body = Body(body_id, corrected_position, yaw, mProv, vehicleRef, halfLength, halfWidth, halfTrackBase, fwdSpeed, bckwdSpeed, rotationSpeed)
        body.engineStarted = True
        body.mass = cfg.get('mass', 30000.0)
        power = cfg.get('enginePower', 0.0)
        body.driveScale = _clamp(power * 1000.0 / (18.0 * body.mass), 0.45, 1.4) if power > 0 else 1.0
        body.minPlaneNormalY = cfg.get('minPlaneNormalY')
        if _diag is not None:
            _diag.log('[22] slope limit body %s: physics[minPlaneNormalY]=%s (max climb angle %s deg)', body_id, body.minPlaneNormalY, '%.1f' % math.degrees(math.acos(body.minPlaneNormalY)) if body.minPlaneNormalY else 'none - unrestricted')
        world.bodies[body_id] = body
        if becomeControlled:
            world.controlled_body_id = body_id
        if BigWorld is not None:
            try:
                player = BigWorld.player()
                isOfflineControlled = becomeControlled and player is not None and getattr(player, 'isOffline', False) and getattr(player, 'playerVehicleID', 0) == body_id
                if isOfflineControlled:
                    if getattr(player, 'filter', None) is not None:
                        player.filter.ignoreInputs = True
                    if veh is not None:
                        if getattr(veh, 'filter', None) is not None:
                            veh.filter.ignoreInputs = True
                    if mProv is not None:
                        try:
                            mProv.target = None
                            initMatrix = Math.Matrix()
                            try:
                                initMatrix.setRotateYPR((float(yaw), 0.0, 0.0))
                            except Exception:
                                pass

                            initMatrix.translation = Math.Vector3(float(corrected_position[0]), float(corrected_position[1]), float(corrected_position[2]))
                            mProv.setStaticTransform(initMatrix)
                        except Exception:
                            pass

                    try:
                        model = getattr(veh, 'model', None)
                        if model is not None:
                            model.matrix = mProv
                    except Exception:
                        pass

                    try:
                        appearance_obj = getattr(veh, 'appearance', None)
                        compoundModel = getattr(appearance_obj, 'compoundModel', None) if appearance_obj is not None else None
                        if compoundModel is not None:
                            compoundModel.matrix = mProv
                    except Exception:
                        pass

                    inputHandler = getattr(player, 'inputHandler', None)
                    ctrl = getattr(inputHandler, 'ctrl', None) if inputHandler is not None else None
                    cam = getattr(ctrl, 'camera', None) if ctrl is not None else None
                    ownMProv = getattr(player, '_PlayerAvatar__ownVehicleMProv', None)
                    if cam is not None and ownMProv is not None and hasattr(cam, 'vehicleMProv'):
                        try:
                            ownMProv.target = None
                            cam.vehicleMProv = ownMProv
                        except Exception:
                            pass

                elif veh is not None:
                    try:
                        if getattr(veh, 'filter', None) is not None:
                            veh.filter.ignoreInputs = True
                    except Exception:
                        pass

                    if mProv is not None:
                        try:
                            mProv.target = None
                            initMatrix = Math.Matrix()
                            try:
                                initMatrix.setRotateYPR((float(yaw), 0.0, 0.0))
                            except Exception:
                                pass

                            initMatrix.translation = Math.Vector3(float(corrected_position[0]), float(corrected_position[1]), float(corrected_position[2]))
                            mProv.setStaticTransform(initMatrix)
                        except Exception:
                            pass

            except Exception:
                pass

        set_vstate(body_id, 'ALIVE', 'physics body created')
        life_log('VEHICLE ADD', body_id, 'physics body registered', requested=tuple(round(float(c), 1) for c in position), final=tuple(round(float(c), 1) for c in corrected_position), controlled=becomeControlled, caller=_caller_path(5))
        return body_id


def _settle_dead(body):
    """The hull stops where it died; if it was a little above the ground (the body is removed in one tick) it is put on the ground."""
    try:
        player = BigWorld.player()
        spaceID = getattr(player, 'spaceID', None)
        if spaceID is None:
            return
        groundY = _get_ground_height(spaceID, body.x, body.z, getattr(body, 'groundY', body.y), body.id)
        if groundY is not None and abs(body.y - groundY) < 3.0:
            body.y = groundY + _GROUND_OFFSET
    except Exception:
        pass

    return


def remove_body(body_id, dead=False, why=''):
    """Take the body out of the simulation. dead=True: the vehicle was destroyed - its death transform is stored for the wreck model
    (wreck_matrix) and the id is registered as dead: it never gets a physics body again (add_vehicle refuses it)."""
    body = world.bodies.pop(body_id, None)
    if body is not None and body.mProv is not None:
        _removedMProv[body_id] = body.mProv
    if body is not None and dead:
        _settle_dead(body)
        _wreckHulls[body_id] = body
        if Math is not None:
            if body_id not in _deathMatrix:
                dm = _deathMatrix[body_id] = Math.Matrix()
                _write_matrix(dm, body)
        _deadIds.add(body_id)
        set_vstate(body_id, 'DYING', why or 'removed from the simulation at death')
    elif not dead:
        _wreckHulls.pop(body_id, None)
    if _diag is not None:
        life_log('VEHICLE REMOVE', body_id, why or ('destroyed' if dead else 'removed'), deathPos=(round(body.x, 1), round(body.y, 1), round(body.z, 1)) if body is not None else None, hadBody=body is not None, caller=_caller_path(4))
    if world.controlled_body_id == body_id:
        world.controlled_body_id = 0
    return


def set_control(body_id, forward=0, rotation=0, **kwargs):
    body = world.bodies.get(body_id)
    if body is None and world.controlled_body_id:
        body = world.bodies.get(world.controlled_body_id)
    if body is None:
        return
    else:
        body.forward = forward
        body.rotation = rotation
        return


def moveMirnyBody(body, position):
    body.x, body.y, body.z = position
    body.groundY = body.centerHeight = body.y
    body.cornerHeights = [body.y] * 4
    body.pitch = body.roll = body.vy = 0.0
    body.currentSpeed = body.currentRotationSpeed = 0.0
    body.forward = body.rotation = 0
    body.isGrounded = True
    _apply(body)
    resetMirnyVehicleWater(body.id, position)
    return


def resetMirnyVehicleWater(vehicleID, position=None):
    """Synchronize a teleported entity and clear stale native underwater state.

    _apply deliberately skips vehicles whose visual is not started. During a
    phase teleport that left bot entities at their old (sometimes flooded)
    position while the physics hull was already on the new phase terrain.
    """
    if BigWorld is None or Math is None:
        return
    vehicle = BigWorld.entity(vehicleID)
    if vehicle is None:
        return
    else:
        body = world.get_body(vehicleID)
        if position is None and body is not None:
            position = (
             body.x, body.y, body.z)
        if position is None:
            return
        point = Math.Vector3(float(position[0]), float(position[1]), float(position[2]))
        try:
            vehicle.position = point
        except Exception:
            pass

        try:
            matrix = Math.Matrix()
            if body is not None:
                _write_matrix(matrix, body)
            else:
                matrix.setTranslate(point)
            if body is not None and body.mProv is not None:
                body.mProv.target = None
                body.mProv.setStaticTransform(matrix)
            vehicle.matrix = body.mProv if body is not None and body.mProv is not None else matrix
        except Exception:
            pass

        try:
            vehicleFilter = getattr(vehicle, 'filter', None)
            if vehicleFilter is not None:
                vehicleFilter.position = point
                vehicleFilter.setPosDir(point, vehicle.direction, 0.0)
        except Exception:
            pass

        appearance = getattr(vehicle, 'appearance', None)
        sensors = [getattr(vehicle, 'waterSensor', None), getattr(appearance, 'waterSensor', None)]
        for sensor in sensors:
            if sensor is None:
                continue
            for attr in ('isUnderWater', 'isUnderwater', 'underwater', '_isUnderWater',
                         '_isUnderwater'):
                try:
                    if hasattr(sensor, attr):
                        setattr(sensor, attr, False)
                except Exception:
                    pass

            for attr in ('drowningTime', '_drowningTime', 'underwaterTime', '_underwaterTime'):
                try:
                    if hasattr(sensor, attr):
                        setattr(sensor, attr, 0.0)
                except Exception:
                    pass

        for attr in ('isUnderWater', 'isUnderwater'):
            try:
                if hasattr(appearance, attr):
                    setattr(appearance, attr, False)
            except Exception:
                pass

        return


def reviveMirnyBody(vehicleID, position):
    body = world.bodies.get(vehicleID) or _wreckHulls.pop(vehicleID, None)
    if body is None:
        return False
    else:
        _deadIds.discard(vehicleID)
        _deathMatrix.pop(vehicleID, None)
        _removedMProv.pop(vehicleID, None)
        _vstate.pop(vehicleID, None)
        world.bodies[vehicleID] = body
        body.dead = False
        set_vstate(vehicleID, 'ALIVE', 'Mirny phase respawn')
        moveMirnyBody(body, position)
        return True


def get_body_matrix(body_id):
    body = world.bodies.get(body_id)
    if body is None or Math is None:
        return
    m = Math.Matrix()
    try:
        m.setRotateYPR((body.yaw, body.pitch, body.roll))
    except Exception:
        pass

    m.translation = Math.Vector3(body.x, body.y, body.z)
    return m


_TRACK_VISUAL_MAX_STEER_ANGLE = 0.5
_TRACK_VISUAL_STEER_GAIN = 0.9

def _drive_wheels_visual(vehicle, appearance, wheels, cache, left, right, rotationSpeed):
    try:
        if not wheels:
            return False
        else:
            angle = rotationSpeed * _TRACK_VISUAL_STEER_GAIN
            if (left + right) * 0.5 < 0.0:
                angle = -angle
            if angle > _TRACK_VISUAL_MAX_STEER_ANGLE:
                angle = _TRACK_VISUAL_MAX_STEER_ANGLE
            elif angle < -_TRACK_VISUAL_MAX_STEER_ANGLE:
                angle = -_TRACK_VISUAL_MAX_STEER_ANGLE
            if cache.get('linked') is not wheels:
                cache['linked'] = wheels
                cache['wheelVals'] = None
                steerCount = len(getattr(vehicle, 'wheelsSteeringFilters', None) or ())
                if not steerCount:
                    cfg = getattr(getattr(appearance.typeDescriptor, 'chassis', None), 'generalWheelsAnimatorConfig', None)
                    try:
                        steerCount = cfg.getSteerableWheelsCount() if cfg is not None else 0
                    except Exception:
                        steerCount = 0

                cache['steerCount'] = steerCount
            if cache.get('wheelVals') != (left, right, angle):
                cache['wheelVals'] = (
                 left, right, angle)

                def getWheelScrollLeft():
                    return left

                def getWheelScrollRight():
                    return right

                wheels.overrideScrollDataLink(getWheelScrollLeft, getWheelScrollRight)
                steerCount = cache.get('steerCount') or 0
                if steerCount and hasattr(wheels, 'overrideSteeringDataLink'):

                    def getWheelAngle():
                        return angle

                    wheels.overrideSteeringDataLink([getWheelAngle] * steerCount)
            return True

    except Exception:
        return False

    return


def _drive_track_visuals(body, vehicle, appearance, speed, rotationSpeed, halfTrackBase):
    """
    Общая анимация гусениц/колёс — та же логика, что и для ботов
    (см. gui/mods/offhangar/bots.py:_botTrackScroll), но теперь применяется
    и к машине игрока. Раньше игрок анимировался напрямую через
    flt.leftTrackScroll/rightTrackScroll без активации
    trackScrollController и без changeEngineMode, из-за чего гусеницы
    визуально либо не крутились, либо крутились некорректно по сравнению
    с ботами.
    """
    if appearance is None:
        return False
    else:
        turn = rotationSpeed * halfTrackBase
        left = speed + turn
        right = speed - turn
        if abs(turn) > abs(speed) * 0.5:
            direction = 4 if rotationSpeed > 0 else 8
        elif speed > 0:
            direction = 1
        elif speed < 0:
            direction = 2
        else:
            direction = 0
        moving = abs(speed) > 0.01 or abs(rotationSpeed) > 0.01
        mode = (2 if moving else 1, direction)
        cache = getattr(body, '_trackVisualCache', None)
        if cache is None:
            cache = {'vals': None, 'mode': None, 
               'linked': None, 
               'tscReady': False}
            body._trackVisualCache = cache
        try:
            wheels = None
            try:
                if getattr(appearance.typeDescriptor, 'isWheeledVehicle', False):
                    wheels = getattr(appearance, 'wheelsAnimator', None)
            except Exception:
                wheels = None

            if wheels is not None:
                _drive_wheels_visual(vehicle, appearance, wheels, cache, left, right, rotationSpeed)
            else:
                tsc = getattr(appearance, 'trackScrollController', None)
                if tsc is not None:
                    if not cache.get('tscReady', False):
                        tsc.activate()
                        flt = getattr(appearance, 'filter', None)
                        if flt is not None:
                            tsc.setData(flt)
                        cache['tscReady'] = True
                    if cache['vals'] != (left, right):
                        tsc.setExternal(left, right)
                        cache['vals'] = (left, right)
                else:
                    update = getattr(appearance, 'updateTracksScroll', None)
                    if update is not None and cache['vals'] != (left, right):
                        update(left, right)
                        cache['vals'] = (left, right)
            try:
                if cache['mode'] != mode:
                    appearance.changeEngineMode(mode)
                    cache['mode'] = mode
            except Exception:
                pass

            return True
        except Exception:
            body._trackVisualCache = None
            return False

        return


def _corner_offsets(yaw, halfLength, halfWidth):
    sy = math.sin(yaw)
    cy = math.cos(yaw)
    corners = []
    for f in (halfLength, -halfLength):
        for r in (halfWidth, -halfWidth):
            dx = f * sy + r * cy
            dz = f * cy - r * sy
            corners.append((dx, dz))

    return corners


_dynLogged = {}
_VC_SHRINK = 1.0
_vcLogged = {'n': 0, 'pairs': {}}

def _obb_overlap(ax, az, ayaw, ahl, ahw, bx, bz, byaw, bhl, bhw):
    """2-D separating-axis test of two oriented rectangles (forward = (sin yaw, cos yaw), right = (cos yaw, -sin yaw)).
    None when they do not overlap, else (depth, nx, nz): the smallest penetration and its axis pointing from B to A."""
    dx = ax - bx
    dz = az - bz
    sa = math.sin(ayaw)
    ca = math.cos(ayaw)
    sb = math.sin(byaw)
    cb = math.cos(byaw)
    best = None
    for ux, uz in ((sa, ca), (ca, -sa), (sb, cb), (cb, -sb)):
        d = dx * ux + dz * uz
        pa = ahl * abs(sa * ux + ca * uz) + ahw * abs(ca * ux - sa * uz)
        pb = bhl * abs(sb * ux + cb * uz) + bhw * abs(cb * ux - sb * uz)
        depth = pa + pb - abs(d)
        if depth <= 0.0:
            return
        if best is None or depth < best[0]:
            sign = 1.0 if d >= 0.0 else -1.0
            best = (depth, ux * sign, uz * sign)

    return best


def _vehicle_collision(body, prevYaw, dx, dz):
    """Step B of the tick: hull vs other living hulls, decided BEFORE any ground / static / terrain logic and without ever touching Y.
    The requested pose (old position + (dx, dz), new yaw) must not be a deeper overlap than the current one:
      * moving into the other hull: only the tangential part of the move is kept (slide along its side);
      * if the slide still overlaps: the move is stopped;
      * if the turn on the spot would push the hull into the other one: the turn is refused (yaw restored).
    Nothing is pushed out and nothing is teleported. Returns the (possibly reduced) (dx, dz); body.yaw may be restored."""
    ox = body.x
    oz = body.z
    hl = body.halfLength * _VC_SHRINK
    hw = body.halfWidth * _VC_SHRINK
    others = []
    reach = math.hypot(dx, dz) + math.hypot(hl, hw)
    obstacles = dict(_wreckHulls)
    obstacles.update(world.bodies)
    for other in obstacles.itervalues():
        if other is body:
            continue
        if math.hypot(other.x - ox, other.z - oz) > reach + math.hypot(other.halfLength, other.halfWidth):
            continue
        if abs(other.y - body.y) > 3.2:
            continue
        others.append(other)

    if not others:
        return (dx, dz)
    else:
        origLen = math.sqrt(dx * dx + dz * dz)
        for _pass in range(2):
            for other in others:
                ohl = other.halfLength * _VC_SHRINK
                ohw = other.halfWidth * _VC_SHRINK
                cur = _obb_overlap(ox, oz, prevYaw, hl, hw, other.x, other.z, other.yaw, ohl, ohw)
                new = _obb_overlap(ox + dx, oz + dz, body.yaw, hl, hw, other.x, other.z, other.yaw, ohl, ohw)
                if new is None:
                    if cur is None:
                        steps = max(1, int(math.ceil(math.hypot(dx, dz) / 0.4)))
                        for step in xrange(1, steps):
                            t = float(step) / steps
                            hit = _obb_overlap(ox + t * dx, oz + t * dz, body.yaw, hl, hw, other.x, other.z, other.yaw, ohl, ohw)
                            if hit is not None:
                                _vc_log(body, other, (ox, oz), (ox + dx, oz + dz), hit[1:], hit[0], 'swept hull stop')
                                t = float(step - 1) / steps
                                dx *= t
                                dz *= t
                                break

                    continue
                if cur is not None and new[0] <= cur[0] + 0.001:
                    continue
                requested = (
                 round(ox + dx, 2), round(oz + dz, 2))
                nx, nz = new[1], new[2]
                into = dx * nx + dz * nz
                sx, sz = dx, dz
                if into < 0.0:
                    sx = dx - into * nx
                    sz = dz - into * nz
                slide = _obb_overlap(ox + sx, oz + sz, body.yaw, hl, hw, other.x, other.z, other.yaw, ohl, ohw)
                if slide is None or cur is not None and slide[0] <= cur[0] + 0.001:
                    action = 'slide along the other hull'
                    dx, dz = sx, sz
                else:
                    dx = 0.0
                    dz = 0.0
                    turned = _obb_overlap(ox, oz, body.yaw, hl, hw, other.x, other.z, other.yaw, ohl, ohw)
                    if turned is not None and (cur is None or turned[0] > cur[0] + 0.001):
                        body.yaw = prevYaw
                        action = 'stop, turn refused (rollback of yaw)'
                    else:
                        action = 'stop'
                _vc_log(body, other, (ox, oz), requested, (nx, nz), new[0], action)

        newLen = math.sqrt(dx * dx + dz * dz)
        if origLen > 1e-06 and newLen < origLen - 1e-06:
            body.currentSpeed *= max(0.0, newLen / origLen) if newLen > 1e-06 else 0.0
        return (
         dx, dz)


_vcRamPairs = {}

def _vc_ram(body, other):
    """Ram damage between two living hulls ('RAM' attack reason): roughly impact speed^2 x mass share, the
    Turbocharger doubles it. Throttled once per ordered pair per second."""
    try:
        import time
        now = time.time()
        key = (body.id, other.id)
        last = _vcRamPairs.get(key)
        if last is not None and now - last < 1.0:
            return
        _vcRamPairs[key] = now
        impact = abs(getattr(body, 'recentSpeed', 0.0))
        if impact < 6.0:
            return
        massSelf = _get_body_mass(body)
        massOther = _get_body_mass(other)
        if massSelf <= 0 or massOther <= 0:
            return
        factor = 4.0 * nitroRamFactor(body.id)
        dmgToOther = impact * impact * factor * massSelf / (massSelf + massOther)
        dmgToSelf = impact * impact * factor * 0.35 * massOther / (massSelf + massOther)
        try:
            from gui.mods.offhangar import shooting
            reason = shooting._getAttackReason('RAM')
            if dmgToOther >= 5.0:
                shooting._applyDamage(other.id, int(dmgToOther), body.id, reason)
            if dmgToSelf >= 5.0:
                shooting._applyDamage(body.id, int(dmgToSelf), other.id, reason)
        except Exception:
            if _diag is not None:
                _diag.exception('physics: ram damage')

        if _diag is not None:
            _diag.log('[35] RAM %s->%s impact=%.1f dmg other=%.0f dmg self=%.0f', body.id, other.id, impact, dmgToOther, dmgToSelf)
    except Exception:
        if _diag is not None:
            _diag.exception('physics: _vc_ram')

    return


def _vc_log(body, other, old, requested, normal, depth, action):
    """[35] VEHICLE COLLISION: once per pair per 2 s."""
    _vc_ram(body, other)
    import time
    now = time.time()
    key = (body.id, other.id)
    last = _vcLogged['pairs'].get(key)
    if last is not None and now - last < 2.0:
        return
    else:
        _vcLogged['pairs'][key] = now
        if _vcLogged['n'] >= 120 or _diag is None:
            return
        _vcLogged['n'] += 1
        dist = math.sqrt((other.x - old[0]) ** 2 + (other.z - old[1]) ** 2)
        _diag.log('[35] VEHICLE COLLISION %s %s with %s: old=(%.2f, %.2f) requested=(%.2f, %.2f) contact=(%.2f, %.2f) centre distance=%.2f penetration=%.2f m -> %s | speed=%.2f', 'PLAYER' if body.id == world.controlled_body_id else 'bot', body.id, other.id, old[0], old[1], requested[0], requested[1], (old[0] + other.x) * 0.5, (old[1] + other.z) * 0.5, dist, depth, action, body.currentSpeed)
        return


def _cast_ground(spaceID, x, z, topY, bottomY, excludeId, refY=None):
    """Vertical ray down for the ground under (x, z): the first hit that is NOT another vehicle.
    wg_collideDynamicStatic returns (point, isDynamic, entityID, partIdx, matKind); isDynamic = the ray hit a vehicle's collision model
    (ProjectileMover.collideDynamicAndStatic reads it the same way). The ground samples used to take that point as 'ground', so a tank
    standing within a hull length of another one was lifted onto its roof (height snaps of 0.6-1.5 m on flat terrain in the Fix21 log).
    A vehicle hit is skipped: the ray is repeated from just below the vehicle's top."""
    for _ in range(6):
        hit = collide_dynamic_static(spaceID, Math.Vector3(x, topY, z), Math.Vector3(x, bottomY, z), 1, excludeId, -1, 0)
        if hit is None:
            return
        try:
            isDynamic = bool(hit[1])
        except Exception:
            isDynamic = False

        if isDynamic or refY is not None and _destr is not None and float(hit[0].y) > refY + _GROUND_SNAP_DISTANCE:
            hy = float(hit[0].y)
            mat = _destr.material_at(spaceID, Math.Vector3(x, hy + 0.2, z), Math.Vector3(x, hy - 0.05, z))
            if mat is not None and mat[2] is not None:
                if _destr._MATKIND_MIN <= int(mat[2]) <= _destr._MATKIND_MAX:
                    body = world.bodies.get(excludeId)
                    if body is not None:
                        body.destrGroundSkipped = getattr(body, 'destrGroundSkipped', 0) + 1
                        body.destrGroundLast = (round(x, 1), round(z, 1), round(hy, 2), int(mat[2]))
                    key = (
                     excludeId, int(x), int(z))
                    if key not in _dynLogged and len(_dynLogged) < 120 and _diag is not None:
                        _dynLogged[key] = 1
                        _diag.log('[36] ground sample of body %s at (%.1f, %.1f): destructible matKind %s top y=%.2f is %.2f m above the reference ground %.2f - not ground, ray repeated below it', excludeId, x, z, int(mat[2]), hy, hy - refY, refY)
                    topY = hy - 0.05
                    if topY <= bottomY:
                        return
                    continue
            return hit
        other = hit[2] if len(hit) > 2 else None
        body = world.bodies.get(excludeId)
        if body is not None:
            body.dynGroundSkipped = getattr(body, 'dynGroundSkipped', 0) + 1
            body.dynGroundLast = (other, float(hit[0].y))
        key = (
         excludeId, other)
        if key not in _dynLogged and len(_dynLogged) < 60 and _diag is not None:
            _dynLogged[key] = 1
            _diag.log('[30] ground sample of body %s at (%.1f, %.1f) hit VEHICLE %s (top y=%.2f): ignored as ground, ray repeated below it', excludeId, x, z, other, float(hit[0].y))
        topY = float(hit[0].y) - 0.02
        if topY <= bottomY:
            return

    return hit


def _get_ground_height(spaceID, x, z, fallbackY, excludeId):
    if BigWorld is None or Math is None:
        return
    try:
        base = float(fallbackY)
        for raiseValue, depthValue in _GROUND_RAY_STEPS:
            hit = _cast_ground(spaceID, x, z, base + raiseValue, base - depthValue, excludeId, base)
            if hit is not None:
                return float(hit[0].y)

        hit = _cast_ground(spaceID, x, z, base + 500.0, base - 2000.0, excludeId)
        if hit is not None:
            return float(hit[0].y)
        hit = _cast_ground(spaceID, x, z, 3000.0, -500.0, excludeId)
        if hit is not None:
            return float(hit[0].y)
    except Exception:
        pass

    return


def _sample_corners_and_tilt(spaceID, body, dt):
    corners = _corner_offsets(body.yaw, body.halfLength, body.halfWidth)
    localCorners = (
     (
      body.halfWidth, body.halfLength),
     (
      -body.halfWidth, body.halfLength),
     (
      body.halfWidth, -body.halfLength),
     (
      -body.halfWidth, -body.halfLength))
    prevHeights = getattr(body, 'cornerHeights', None)
    if not isinstance(prevHeights, list) or len(prevHeights) != 4:
        prevHeights = [
         float(body.y)] * 4
    topHint = getattr(body, 'groundY', body.y)
    heights = []
    for i, corner in enumerate(corners):
        dx, dz = corner
        h = _get_ground_height(spaceID, body.x + dx, body.z + dz, topHint, body.id)
        if h is None:
            h = prevHeights[i]
        heights.append(float(h))

    prevCenter = getattr(body, 'centerHeight', sum(heights) * 0.25)
    centerHeight = _get_ground_height(spaceID, body.x, body.z, topHint, body.id)
    if centerHeight is None:
        centerHeight = prevCenter
    centerHeight = float(centerHeight)
    body.centerHeight = centerHeight
    # shortcut: corner rays can hit static geometry (roofs/walls), not just terrain,
    # and would lift the hull onto the roof (levitation). Clamp corners to the
    # suspension band around the TRUE center-ground so roofs/walls are treated as
    # obstacles, not ground. Revisit if real cliff-hanging is ever desired.
    lowBound = centerHeight - _SUSPENSION_MAX_DROP
    highBound = centerHeight + _SUSPENSION_MAX_LIFT
    heights = [min(max(h, lowBound), highBound) for h in heights]
    body.cornerHeights = heights
    frHeight, flHeight, brHeight, blHeight = heights
    avgHeight = sum(heights) * 0.25
    frontHeight = (frHeight + flHeight) * 0.5
    backHeight = (brHeight + blHeight) * 0.5
    rightHeight = (frHeight + brHeight) * 0.5
    leftHeight = (flHeight + blHeight) * 0.5
    # 20.12.2026: a corner ray that hit a roof, a lamppost, a wreck or the rim of a slope tilted the hull
    # and (through the suspension lift) HEIGHT it into the air - "levitation on any terrain change".
    # A corner further than _CORNER_TRUST_DIST from the centre ground is treated as an obstacle and
    # replaced with the centre ground; only consistent corners drive the tilt.
    _CORNER_TRUST_DIST = 0.35
    trusted = [h if abs(h - centerHeight) <= _CORNER_TRUST_DIST else centerHeight for h in heights]
    frHeight, flHeight, brHeight, blHeight = trusted
    frontHeight = (frHeight + flHeight) * 0.5
    backHeight = (brHeight + blHeight) * 0.5
    rightHeight = (frHeight + brHeight) * 0.5
    leftHeight = (flHeight + blHeight) * 0.5
    targetPitch = math.atan2(backHeight - frontHeight, 2.0 * body.halfLength)
    targetRoll = math.atan2(rightHeight - leftHeight, 2.0 * body.halfWidth)
    body.planeNormalY = 1.0 / math.sqrt(1.0 + math.tan(targetPitch) ** 2 + math.tan(targetRoll) ** 2)
    targetPitch = _clamp(targetPitch, -_MAX_TILT_ANGLE, _MAX_TILT_ANGLE)
    targetRoll = _clamp(targetRoll, -_MAX_TILT_ANGLE, _MAX_TILT_ANGLE)
    # Anchor the hull height to the ground under the CENTRE only: corner rays can
    # hit roofs/walls, and the old corner-average + lift pushed the hull metres
    # up (levitation). Corners still drive the tilt (clamped above).
    targetY = centerHeight + _GROUND_OFFSET
    return (targetY, targetPitch, targetRoll)


def _resolve_horizontal_collision(spaceID, body, dx, dz):
    """
    4-point hull collision: casts one ray from each of the tank's four hull
    corners (front-left/right, back-left/right - via _corner_offsets, so it
    correctly follows the vehicle's current yaw) along the movement vector.
    The shortest allowed distance among the four corners is used, so the
    tank stops as soon as ANY corner would clip through a wall/object, not
    just its centerline or two side points like before.
    """
    if spaceID is None or BigWorld is None or Math is None:
        return (dx, dz)
    else:
        moveLen = math.sqrt(dx * dx + dz * dz)
        if moveLen < 1e-06:
            return (dx, dz)
        baseY = getattr(body, 'groundY', body.y)
        testHeight = baseY + _COLLISION_HEIGHT_OFFSET
        corners = _corner_offsets(body.yaw, body.halfLength * _COLLISION_SIDE_FACTOR, body.halfWidth * _COLLISION_SIDE_FACTOR)
        minAllowed = moveLen
        for cornerDx, cornerDz in corners:
            startX = body.x + cornerDx
            startZ = body.z + cornerDz
            fromPos = Math.Vector3(startX, testHeight, startZ)
            toPos = Math.Vector3(startX + dx, testHeight, startZ + dz)
            try:
                hit = collide_dynamic_static(spaceID, fromPos, toPos, 1, body.id, -1, 0)
            except Exception:
                hit = None

            if hit is not None:
                hitPoint = hit[0]
                hitDx = hitPoint.x - startX
                hitDz = hitPoint.z - startZ
                hitDist = math.sqrt(hitDx * hitDx + hitDz * hitDz)
                allowed = max(0.0, hitDist - _COLLISION_SKIN)
                if allowed < minAllowed:
                    minAllowed = allowed
                    try:
                        body.hullHitVehicle = (hit[2], hitDist) if hit[1] else None
                    except Exception:
                        body.hullHitVehicle = None

        if minAllowed >= moveLen:
            return (dx, dz)
        scale = minAllowed / moveLen
        return (dx * scale, dz * scale)


def _limit_climb_angle(body, dx, dz, targetY):
    """
    Prevent the tank from driving up (being snapped/lifted onto) surfaces
    that are steeper than _MAX_CLIMB_ANGLE (e.g. vertical walls, cliffs,
    or anything a tracked vehicle realistically could not climb).

    Compares how much the ground height rose (targetY vs. the ground
    height we were on before this tick's move, body.groundY) against how
    far the vehicle actually travelled horizontally this tick. If the
    implied slope angle exceeds the limit, the horizontal move is
    reverted and the vehicle is treated as if it hit a wall.

    Returns (dx, dz, blocked) where dx/dz are the (possibly reverted)
    deltas already applied to body.x/body.z, and blocked is True if the
    climb was rejected.
    """
    moveDist = math.sqrt(dx * dx + dz * dz)
    if moveDist <= 0.0001:
        return (dx, dz, False)
    prevGroundY = getattr(body, 'groundY', body.y)
    climbHeight = targetY - prevGroundY
    if climbHeight <= _MAX_CLIMB_ANGLE_MIN_HEIGHT:
        return (dx, dz, False)
    climbAngle = math.atan2(climbHeight, moveDist)
    if climbAngle <= _MAX_CLIMB_ANGLE:
        return (dx, dz, False)
    body.x -= dx
    body.z -= dz
    body.currentSpeed = 0.0
    return (0.0, 0.0, True)


def _update_speed_smoothing(body, dt):
    if not body.isGrounded:
        body.currentRotationSpeed = 0.0
        return
    if body.forward > 0:
        targetSpeed = body.fwdSpeed
    elif body.forward < 0:
        targetSpeed = -body.bckwdSpeed
    else:
        targetSpeed = 0.0
    cur = body.currentSpeed
    speedLimit = body.fwdSpeed if cur >= 0.0 else body.bckwdSpeed
    speedFraction = _clamp(abs(cur) / max(speedLimit, 0.1), 0.0, 1.0)
    if not targetSpeed:
        rate = _COAST_DECEL
    elif cur * targetSpeed < 0.0:
        targetSpeed = 0.0
        rate = _FORWARD_DECEL
    elif abs(targetSpeed) > abs(cur):
        direction = 1.0 if targetSpeed > 0.0 else -1.0
        baseRate = _FORWARD_ACCEL if direction > 0.0 else _BACKWARD_ACCEL
        slope = math.sin(body.pitch) * direction
        rate = max(0.4, baseRate * getattr(body, 'driveScale', 1.0) * (1.0 - 0.6 * speedFraction ** 2) + 4.0 * slope)
    else:
        rate = _FORWARD_DECEL
    step = rate * dt
    if targetSpeed > cur:
        body.currentSpeed = min(targetSpeed, cur + step)
    elif targetSpeed < cur:
        body.currentSpeed = max(targetSpeed, cur - step)
    targetRotSpeed = body.rotation * body.rotationSpeed * (1.0 - 0.2 * speedFraction)
    if _ROTATION_ACCEL <= 0.0:
        body.currentRotationSpeed = targetRotSpeed
    else:
        curRot = body.currentRotationSpeed
        rotStep = _ROTATION_ACCEL * dt
        if targetRotSpeed > curRot:
            body.currentRotationSpeed = min(targetRotSpeed, curRot + rotStep)
        elif targetRotSpeed < curRot:
            body.currentRotationSpeed = max(targetRotSpeed, curRot - rotStep)
    return


def _update_track_scroll(body, dt):
    linearSpeed = body.currentSpeed
    angularSpeed = body.currentRotationSpeed
    vLeft = linearSpeed + angularSpeed * body.halfTrackBase
    vRight = linearSpeed - angularSpeed * body.halfTrackBase
    body.scrollLeft += vLeft * dt * _TRACK_SCROLL_SCALE * _TRACK_SCROLL_DIRECTION
    body.scrollRight += vRight * dt * _TRACK_SCROLL_SCALE * _TRACK_SCROLL_DIRECTION
    wrap = _TRACK_SCROLL_WRAP
    if wrap > 0.0:
        body.scrollLeft = math.fmod(body.scrollLeft, wrap)
        body.scrollRight = math.fmod(body.scrollRight, wrap)
    return


def _get_body_mass(body):
    mass = getattr(body, 'mass', 0.0)
    if mass > 0.0:
        return mass
    else:
        mass = 30000.0
        if body.vehicleRef is not None:
            try:
                veh = body.vehicleRef()
            except Exception:
                veh = None

            if veh is not None:
                td = getattr(veh, 'typeDescriptor', None)
                if td is not None:
                    try:
                        mass = abs(float(td.physics['weight']))
                    except Exception:
                        mass = 30000.0

        body.mass = mass
        return mass


def _is_destructible_broken(chunkID, destrIndex, matKind, destrType):
    if AreaDestructibles is None:
        return False
    else:
        key = (
         chunkID, destrIndex, matKind, destrType)
        if key in _ram_broken:
            return True
        if _destr is not None and _destr.is_destroyed(chunkID, destrIndex, matKind):
            return True
        manager = getattr(AreaDestructibles, 'g_destructiblesManager', None)
        if manager is not None:
            try:
                ctrl = manager.getController(chunkID)
                if ctrl is not None and ctrl.isDestructibleBroken(destrIndex, matKind, destrType):
                    _ram_broken.add(key)
                    return True
            except Exception:
                pass

        return False


_RAM_OBJECT_RADII = {0: 0.7, 1: 0.5, 2: 1.5, 3: 2.5}

def _order_destructible_destroy(manager, spaceID, chunkID, destrIndex, destrType, matKind, fallYaw, speed, why='scan'):
    if DestructiblesCache is None:
        return
    else:
        key = (
         chunkID, destrIndex, matKind, destrType)
        if key in _ram_broken:
            return
        _ramStats['ordered'] += 1
        if _diag is not None and _ramStats['ordered'] <= 60:
            _diag.log('[24] RAM destructible chunk=%s index=%s type=%s matKind=%s speed=%.1f -> manager.orderDestructibleDestroy', chunkID, destrIndex, destrType, matKind, speed)
        if _destr is not None:
            result = _destr.destroy(spaceID, chunkID, destrIndex, destrType, matKind, fallYaw, speed, False, None, why)
            if result in ('ok', 'already'):
                _ram_broken.add(key)
            return
        try:
            fallSpeed = int(min(3, max(0, abs(speed) / 5.0)))
        except Exception:
            fallSpeed = 0

        try:
            if destrType == DestructiblesCache.DESTR_TYPE_TREE:
                pitchConstr = math.pi / 2.0
                try:
                    res = BigWorld.getDestructibleFallPitchConstr(spaceID, chunkID, destrIndex, fallYaw)
                    if res is not None:
                        pitchConstr = float(res[0])
                except Exception:
                    pass

                data = DestructiblesCache.encodeFallenTree(destrIndex, fallYaw, pitchConstr, fallSpeed)
                manager.orderDestructibleDestroy(chunkID, destrType, data, True, False)
            elif destrType == DestructiblesCache.DESTR_TYPE_FALLING_ATOM:
                data = DestructiblesCache.encodeFallenColumn(destrIndex, fallYaw, fallSpeed)
                manager.orderDestructibleDestroy(chunkID, destrType, data, True, False)
            elif destrType == DestructiblesCache.DESTR_TYPE_FRAGILE:
                data = DestructiblesCache.encodeFragile(destrIndex, False)
                manager.orderDestructibleDestroy(chunkID, destrType, data, True, False)
            elif destrType == DestructiblesCache.DESTR_TYPE_STRUCTURE:
                data = DestructiblesCache.encodeDestructibleModule(destrIndex, matKind, False)
                manager.orderDestructibleDestroy(chunkID, destrType, data, True, False)
            else:
                data = DestructiblesCache.encodeFragile(destrIndex, False)
                manager.orderDestructibleDestroy(chunkID, destrType, data, True, False)
            _ram_broken.add(key)
        except Exception:
            if _diag is not None:
                _diag.exception('physics: orderDestructibleDestroy chunk=%s index=%s type=%s' % (chunkID, destrIndex, destrType))

        return


def _isBushFilename(filename):
    if not filename:
        return False
    try:
        name = str(filename).lower()
    except Exception:
        try:
            name = unicode(filename).lower()
        except Exception:
            return False

    for marker in _BUSH_FILENAME_MARKERS:
        if marker in name:
            return True

    return False


_destrRetry = {}
_destrCache = {}

def _chunk_destructibles(spaceID, chunkID, numDestructibles, chunkPos, cache):
    """Static data of a chunk's destructibles, read from BigWorld once (the scan used to ask for all 1024 indices every 0.1 s)."""
    entries = _destrCache.get(chunkID)
    if entries is not None and (entries or BigWorld.time() < _destrRetry.get(chunkID, 0.0)):
        return entries
    entries = []
    errors = 0
    for destrIndex in range(numDestructibles):
        try:
            filename = BigWorld.getDestructibleFilename(spaceID, chunkID, destrIndex)
        except Exception:
            errors += 1
            continue

        if not filename or _isBushFilename(filename):
            continue
        desc = cache.getDescByFilename(filename)
        if desc is None or desc.get('type') is None:
            continue
        try:
            destrMatrix = BigWorld.getDestructibleMatrix(spaceID, chunkID, destrIndex)
        except Exception:
            continue

        if destrMatrix is None:
            continue
        pos = chunkPos + destrMatrix.translation
        try:
            itemScale = destrMatrix.applyVector((0.0, 1.0, 0.0)).length
        except Exception:
            itemScale = 1.0

        if itemScale <= 0.0:
            itemScale = 1.0
        entries.append((destrIndex, filename, desc, desc.get('type'), pos.x, pos.z, itemScale))

    _destrCache[chunkID] = entries
    _destrRetry[chunkID] = BigWorld.time() + 4.0
    _ramStats['withFilename'] += len(entries)
    if _diag is not None and entries:
        _diag.log('[24] destructibles of chunk %s cached: %d usable of %d slots (lookup errors %d)', chunkID, len(entries), numDestructibles, errors)
    return entries


_ramStats = {'checks': 0, 'withFilename': 0, 'inRange': 0, 'ordered': 0, 'lastLog': 0.0, 'filenameErrors': 0}

def _update_destructible_ramming(body, spaceID, dt, dx, dz, impactSpeed=0.0, blocked=False):
    """impactSpeed: speed the vehicle had when it reached the obstacle (body.currentSpeed is zeroed by the slope / climb checks in the
    same tick, which used to hide the impact from this scan); blocked: the move was stopped this tick -> scan now (not every 0.1 s)."""
    if BigWorld is None or AreaDestructibles is None or DestructiblesCache is None:
        return
    manager = getattr(AreaDestructibles, 'g_destructiblesManager', None)
    cache = getattr(AreaDestructibles, 'g_cache', None)
    if manager is None or cache is None:
        return
    speed = max(abs(body.currentSpeed), impactSpeed)
    if speed < _RAM_MIN_SPEED:
        return
    else:
        now = BigWorld.time()
        nextCheck = getattr(body, 'ramDestructibleCheckTime', 0.0)
        if now < nextCheck and not blocked:
            return
        body.ramDestructibleCheckTime = now + _RAM_DESTRUCTIBLE_CHECK_INTERVAL
        _ramStats['checks'] += 1
        if _diag is not None and now - _ramStats['lastLog'] > 5.0 and body.id == world.controlled_body_id:
            _ramStats['lastLog'] = now
            _diag.log('[24] ramming scan stats: %s', dict((k, v) for k, v in _ramStats.items() if k != 'lastLog'))
            if _destr is not None:
                _diag.log('[27] contact destruction stats: %s', _destr.stats())
        try:
            gridX, gridZ = DestructiblesCache.chunkIndexesFromPosition((body.x, body.y, body.z))
        except Exception:
            return

        if dx != 0.0 or dz != 0.0:
            moveYaw = math.atan2(dx, dz)
        else:
            moveYaw = body.yaw
        mass = _get_body_mass(body)
        if mass <= 0.0:
            return
        instantDamage = 0.5 * mass * speed * speed * 0.00015
        if instantDamage <= 0.0:
            return
        unitMass = getattr(cache, 'unitVehicleMass', 0.0)
        if unitMass <= 0.0:
            unitMass = 30000.0
        radius = max(body.halfLength, body.halfWidth) + _RAM_OBJECT_RADIUS + 3.0
        radiusSq = radius * radius
        moveSign = getattr(body, 'recentSign', 1.0)
        hullSin = math.sin(body.yaw) * moveSign
        hullCos = math.cos(body.yaw) * moveSign
        lookAhead = speed * 0.07
        offsets = set([(0, 0)])
        try:
            localX = body.x - gridX * 100.0
            localZ = body.z - gridZ * 100.0
            border = radius + 5.0
            needNegX = localX < border
            needPosX = localX > 100.0 - border
            needNegZ = localZ < border
            needPosZ = localZ > 100.0 - border
            if needNegX:
                offsets.add((-1, 0))
            if needPosX:
                offsets.add((1, 0))
            if needNegZ:
                offsets.add((0, -1))
            if needPosZ:
                offsets.add((0, 1))
            if needNegX and needNegZ:
                offsets.add((-1, -1))
            if needNegX and needPosZ:
                offsets.add((-1, 1))
            if needPosX and needNegZ:
                offsets.add((1, -1))
            if needPosX and needPosZ:
                offsets.add((1, 1))
        except Exception:
            offsets = set([(0, 0)])

        if not getattr(body, '_chunksRegistered', False):
            try:
                loadedChunks = getattr(manager, '_DestructiblesManager__loadedChunkIDs', None)
                if loadedChunks is None:
                    loadedChunks = getattr(manager, 'loadedChunkIDs', None)
                if loadedChunks is not None:
                    for offX, offZ in offsets:
                        try:
                            chunkID = DestructiblesCache.chunkIDFromChunkIndexes(gridX + offX, gridZ + offZ)
                        except Exception:
                            continue

                        if chunkID not in loadedChunks:
                            try:
                                manager.onChunkLoad(chunkID, 1024)
                            except Exception:
                                pass

                body._chunksRegistered = True
            except Exception:
                pass

        loadedChunks = getattr(manager, '_DestructiblesManager__loadedChunkIDs', None)
        if loadedChunks is None:
            loadedChunks = getattr(manager, 'loadedChunkIDs', None)
        if not loadedChunks:
            return
        chunkMatrixCache = {}
        for offX, offZ in offsets:
            try:
                chunkID = DestructiblesCache.chunkIDFromChunkIndexes(gridX + offX, gridZ + offZ)
            except Exception:
                continue

            numDestructibles = loadedChunks.get(chunkID)
            if not numDestructibles:
                continue
            chunkMatrix = chunkMatrixCache.get(chunkID)
            if chunkMatrix is None:
                try:
                    chunkMatrix = BigWorld.getChunkMatrix(spaceID, chunkID)
                except Exception:
                    chunkMatrix = None

                chunkMatrixCache[chunkID] = chunkMatrix
            if chunkMatrix is None:
                continue
            chunkPos = chunkMatrix.translation
            for destrIndex, filename, desc, destrType, posX, posZ, itemScale in _chunk_destructibles(spaceID, chunkID, numDestructibles, chunkPos, cache):
                distSq = (posX - body.x) * (posX - body.x) + (posZ - body.z) * (posZ - body.z)
                if distSq > radiusSq:
                    continue
                objRadius = _RAM_OBJECT_RADII.get(destrType, 1.0) * min(max(itemScale, 0.7), 1.6)
                along = (posX - body.x) * hullSin + (posZ - body.z) * hullCos
                across = (posX - body.x) * hullCos - (posZ - body.z) * hullSin
                gapSide = abs(across) - (body.halfWidth + objRadius)
                gapAhead = along - (body.halfLength + objRadius + lookAhead)
                if gapSide > 0.0 or gapAhead > 0.0 or along < -body.halfLength * 0.5:
                    continue
                _ramStats['inRange'] += 1
                _scanWhy = 'scan: footprint contact along=%.1f across=%.1f (hull half %.1f x %.1f + object %.1f), edge gap %.2f m, speed %.1f' % (
                 along, across, body.halfLength, body.halfWidth, objRadius, max(gapSide, gapAhead), speed)
                if destrType == DestructiblesCache.DESTR_TYPE_STRUCTURE:
                    modules = desc.get('modules', {})
                    for matKind, moduleDesc in modules.items():
                        if _is_destructible_broken(chunkID, destrIndex, matKind, destrType):
                            continue
                        refHealth = moduleDesc.get('health', 0)
                        if refHealth <= 0:
                            continue
                        if DestructiblesCache.scaledDestructibleHealth(itemScale, refHealth) >= instantDamage:
                            continue
                        _order_destructible_destroy(manager, spaceID, chunkID, destrIndex, destrType, matKind, moveYaw, speed, _scanWhy)

                elif _is_destructible_broken(chunkID, destrIndex, 0, destrType):
                    continue
                refHealth = desc.get('health', 0)
                if refHealth <= 0:
                    continue
                damage = instantDamage
                corr = desc.get('kineticDamageCorrection', 0.0)
                if corr:
                    try:
                        damage *= math.pow(mass / unitMass, corr)
                    except Exception:
                        pass

                if DestructiblesCache.scaledDestructibleHealth(itemScale, refHealth) >= damage:
                    continue
                _order_destructible_destroy(manager, spaceID, chunkID, destrIndex, destrType, 0, moveYaw, speed, _scanWhy)

        return


_scroll = {}

def driveWheels(vehicle, appearance, wheels, cache, left, right, rotationSpeed):
    try:
        if not wheels:
            return False
        else:
            maxAngle = 0.5
            gain = 0.9
            angle = rotationSpeed * gain
            if (left + right) * 0.5 < 0.0:
                angle = -angle
            if angle > maxAngle:
                angle = maxAngle
            elif angle < -maxAngle:
                angle = -maxAngle
            if cache.get('linked') is not wheels:
                cache['linked'] = wheels
                cache['wheelVals'] = None
            steerCount = len(getattr(vehicle, 'wheelsSteeringFilters', None) or ())
            if not steerCount:
                cfg = getattr(getattr(appearance.typeDescriptor, 'chassis', None), 'generalWheelsAnimatorConfig', None)
                try:
                    steerCount = cfg.getSteerableWheelsCount() if cfg is not None else 0
                except Exception:
                    steerCount = 0

            cache['steerCount'] = steerCount
            if cache.get('wheelVals') != (left, right, angle):
                cache['wheelVals'] = (
                 left, right, angle)

                def getWheelScrollLeft():
                    return left

                def getWheelScrollRight():
                    return right

                wheels.overrideScrollDataLink(getWheelScrollLeft, getWheelScrollRight)
            steerCount = cache.get('steerCount') or 0
            if steerCount and hasattr(wheels, 'overrideSteeringDataLink'):

                def getWheelAngle():
                    return angle

                wheels.overrideSteeringDataLink([getWheelAngle] * steerCount)
            return True

    except Exception:
        return False

    return


def trackScroll(vehicle, speed, rotationSpeed, halfWidth):
    appearance = getattr(vehicle, 'appearance', None)
    if appearance is None:
        return False
    else:
        update = getattr(appearance, 'updateTracksScroll', None)
        if update is None:
            return False
        turn = rotationSpeed * halfWidth
        left, right = speed - turn, speed + turn
        if abs(turn) > abs(speed) * 0.5:
            direction = 4 if rotationSpeed > 0 else 8
        elif speed > 0:
            direction = 1
        elif speed < 0:
            direction = 2
        else:
            direction = 0
        moving = abs(speed) > 0.01 or abs(rotationSpeed) > 0.01
        mode = (2 if moving else 1, direction)
        cache = _scroll.get(vehicle.id)
        if cache is None:
            cache = _scroll[vehicle.id] = {'vals': None, 'mode': None, 
               'linked': None}
        try:
            wheels = None
            try:
                if getattr(appearance.typeDescriptor, 'isWheeledVehicle', False):
                    wheels = getattr(appearance, 'wheelsAnimator', None)
            except Exception:
                wheels = None

            if wheels is not None:
                driveWheels(vehicle, appearance, wheels, cache, left, right, rotationSpeed)
            elif cache['vals'] != (left, right):
                update(left, right)
                cache['vals'] = (left, right)
            if cache['mode'] != mode:
                appearance.changeEngineMode(mode)
                cache['mode'] = mode
            return True
        except Exception:
            _scroll.pop(vehicle.id, None)
            return False

        return


def _apply(body):
    if Math is None:
        return
    else:
        if body.vehicleRef is not None:
            veh = body.vehicleRef()
            if veh is None or not getattr(veh, 'isStarted', False):
                return
            try:
                if not veh.isAlive():
                    m = Math.Matrix()
                    try:
                        m.setRotateYPR((body.yaw, body.pitch, body.roll))
                    except Exception:
                        pass

                    m.translation = Math.Vector3(body.x, body.y, body.z)
                    if body.mProv is not None:
                        try:
                            body.mProv.target = None
                            body.mProv.setStaticTransform(m)
                        except Exception:
                            pass

                    elif getattr(body, 'deathMatrix', None) is not None:
                        _write_matrix(body.deathMatrix, body)
                    return
            except Exception:
                return

        m = Math.Matrix()
        try:
            m.setRotateYPR((body.yaw, body.pitch, body.roll))
        except Exception:
            pass

        m.translation = Math.Vector3(body.x, body.y, body.z)
        if body.mProv is not None:
            try:
                body.mProv.target = None
                body.mProv.setStaticTransform(m)
            except Exception:
                pass

        player = BigWorld.player() if BigWorld is not None else None
        if player is not None and getattr(player, 'playerVehicleID', 0) == body.id:
            try:
                if getattr(player, 'filter', None) is not None and not getattr(player.filter, 'ignoreInputs', False):
                    player.filter.ignoreInputs = True
            except Exception:
                pass

            try:
                player.position = Math.Vector3(body.x, body.y, body.z)
                player.direction = Math.Vector3(math.sin(body.yaw), 0.0, math.cos(body.yaw))
            except Exception:
                pass

            try:
                import BWReplay
                BWReplay.injectNonVolatileUpdate(player.id, body.id, Math.Vector3(body.x, body.y, body.z), (
                 body.yaw, 0.0, 0.0))
            except Exception:
                pass

            for attr in ('_PlayerAvatar__ownVehicleStabMProv', '_PlayerAvatar__ownVehicleTurretMProv',
                         '_PlayerAvatar__ownVehicleMProv'):
                prov = getattr(player, attr, None)
                if prov is not None:
                    try:
                        prov.target = None
                        prov.setStaticTransform(m)
                    except Exception:
                        pass

            cm = getattr(player, '_PlayerAvatar__consistentMatrices', None)
            if cm is not None:
                attachedProv = getattr(cm, '_ConsistentMatrices__attachedVehicleMatrix', None)
                if attachedProv is None:
                    attachedProv = getattr(cm, 'attachedVehicleMatrix', None)
                if attachedProv is not None:
                    try:
                        attachedProv.target = None
                        attachedProv.setStaticTransform(m)
                    except Exception:
                        pass

        if body.vehicleRef is not None:
            veh = body.vehicleRef()
            if veh is not None:
                pos = m.translation
                vDir = Math.Vector3(math.sin(body.yaw), 0.0, math.cos(body.yaw))
                try:
                    veh.position = pos
                except Exception:
                    pass

                try:
                    veh.direction = vDir
                except Exception:
                    pass

                try:
                    if body.mProv is not None:
                        veh.matrix = body.mProv
                    else:
                        veh.matrix = m
                except Exception:
                    pass

                vFlt = getattr(veh, 'filter', None)
                if vFlt is not None:
                    try:
                        vFlt.position = pos
                        vFlt.direction = vDir
                    except Exception:
                        pass

                    try:
                        vFlt.setPosDir(pos, vDir, 0.0)
                    except Exception:
                        pass

                    try:
                        vFlt.bodyMatrix = m
                    except Exception:
                        pass

                appearance_obj = getattr(veh, 'appearance', None)
                if appearance_obj is not None:
                    compoundModel = getattr(appearance_obj, 'compoundModel', None)
                    if compoundModel is not None:
                        try:
                            if body.mProv is not None:
                                compoundModel.matrix = body.mProv
                            else:
                                compoundModel.matrix = m
                        except Exception:
                            pass

                    aFlt = getattr(appearance_obj, 'filter', None)
                    if aFlt is not None:
                        try:
                            aFlt.position = pos
                            aFlt.direction = vDir
                        except Exception:
                            pass

                        try:
                            aFlt.bodyMatrix = m
                        except Exception:
                            pass

                    speed = float(body.currentSpeed)
                    rotSpeed = float(body.currentRotationSpeed)
                    trackScroll(veh, speed, rotSpeed, body.halfTrackBase)
                    engineState = getattr(appearance_obj, 'detailedEngineState', None)
                    if engineState is not None:
                        try:
                            engineState.throttle = 1.0 if body.forward or body.rotation else 0.0
                        except Exception:
                            pass

                appearance_obj = getattr(veh, 'appearance', None)
                model = getattr(veh, 'model', None)
                if model is not None:
                    try:
                        model.matrix = m
                    except Exception:
                        try:
                            model.matrix(m)
                        except Exception:
                            pass

                if appearance_obj is not None:
                    compoundModel = getattr(appearance_obj, 'compoundModel', None)
                    if compoundModel is not None:
                        try:
                            compoundModel.matrix = m
                        except Exception:
                            try:
                                compoundModel.matrix(m)
                            except Exception:
                                pass

                    moving = body.forward != 0 or body.rotation != 0
                    speed = float(body.currentSpeed)
                    rotSpeed = float(body.currentRotationSpeed)
                    if body.fwdSpeed > 0.01:
                        speedRatio = min(1.0, abs(speed) / body.fwdSpeed)
                    else:
                        speedRatio = 0.0
                    targetRpmRel = 0.18 + speedRatio * 0.82
                    if body.rotation and abs(speed) < 0.5:
                        targetRpmRel = min(1.0, targetRpmRel + 0.35)
                    rpm = targetRpmRel * 100.0
                    leftScroll = float(body.scrollLeft)
                    rightScroll = float(body.scrollRight)
                    flt = getattr(appearance_obj, 'filter', None)
                    if flt is not None:
                        for attrName, value in (
                         (
                          'averageSpeed', speed),
                         (
                          'averageRotationSpeed', rotSpeed),
                         (
                          'angularSpeed', rotSpeed),
                         ('strafeSpeed', 0.0),
                         (
                          'velocity', Math.Vector3(math.sin(body.yaw) * speed, 0.0, math.cos(body.yaw) * speed))):
                            try:
                                setattr(flt, attrName, value)
                            except Exception:
                                pass

                    detailedEngineState = getattr(appearance_obj, 'detailedEngineState', None)
                    if detailedEngineState is not None:
                        try:
                            detailedEngineState.vehicleSpeedLink = lambda : speed
                            detailedEngineState.rotationSpeedLink = lambda : rotSpeed
                        except Exception:
                            pass

                        try:
                            detailedEngineState.physicRPMLink = lambda : rpm
                            detailedEngineState.physicGearLink = lambda : 1 if moving else 0
                        except Exception:
                            pass

                        try:
                            detailedEngineState.throttle = 1.0 if moving else 0.0
                            detailedEngineState.engineStarted = True
                            detailedEngineState.mode = body.forward
                        except Exception:
                            pass

                    engineAudition = getattr(appearance_obj, 'engineAudition', None)
                    if engineAudition is not None:
                        try:
                            engineAudition.setSpeedInfo((lambda : rotSpeed), (lambda : 0.0))
                            engineAudition.setTracksInfo((lambda : leftScroll), (lambda : 0.0), (lambda : 0.0), (lambda : False))
                        except Exception:
                            pass

                    _drive_track_visuals(body, veh, appearance_obj, speed, rotSpeed, body.halfTrackBase)
                    updateTracksScroll = getattr(appearance_obj, 'updateTracksScroll', None)
                    if updateTracksScroll is not None and getattr(appearance_obj, 'trackScrollController', None) is None:
                        try:
                            updateTracksScroll(leftScroll, rightScroll)
                        except Exception:
                            pass

        return


_last_chunk_check = [
 0.0]

def _log_slope(body, verdict, newNY, prevNY, limitNY, dx, dz, dyaw):
    n = getattr(body, '_slopeLogged', 0)
    body._slopeLogged = n + 1
    if _diag is None or n >= 12:
        return
    _diag.log('[22] slope %s body %s %s: pos=(%.1f, %.1f, %.1f) planeNormalY %.3f (was %.3f) limit %.3f = %.1f deg -> move=(%.2f, %.2f) turn=%.3f', verdict, body.id, 'PLAYER' if body.id == world.controlled_body_id else 'bot', body.x, body.y, body.z, newNY, prevNY, limitNY, math.degrees(math.acos(limitNY)), dx, dz, dyaw)
    return


def _sample_diag(body, spaceID):
    """Temporary diagnostics [15]: where the body is relative to the ground and what drives it (player vs bots)."""
    if _diag is None:
        return
    else:
        try:
            n = getattr(body, '_dbgN', 0)
            body._dbgN = n + 1
            isPlayer = body.id == world.controlled_body_id
            moving = bool(body.forward or body.rotation)
            if isPlayer:
                due = n in (0, 1, 2, 5, 10, 20) or n % 60 == 0 or moving and n % 15 == 0
                cap = 160
            else:
                due = n in (0, 10) or n % 300 == 0
                cap = 5
            if not due or getattr(body, '_dbgLogged', 0) >= cap:
                return
            body._dbgLogged = getattr(body, '_dbgLogged', 0) + 1
            veh = body.vehicleRef() if body.vehicleRef is not None else None
            vpos = None
            vfilter = None
            vflags = None
            if veh is not None:
                try:
                    vpos = tuple(round(c, 2) for c in veh.position)
                except Exception:
                    vpos = '?'

                vf = getattr(veh, 'filter', None)
                vfilter = type(vf).__name__
                vflags = getattr(vf, 'ignoreInputs', '-')
            try:
                provY = round(Math.Matrix(body.mProv).translation.y, 2) if body.mProv is not None else None
            except Exception:
                provY = '?'

            rayGround = None
            if isPlayer and spaceID is not None and n in (0, 5, 20):
                try:
                    rayGround = _get_ground_height(spaceID, body.x, body.z, body.y, body.id)
                except Exception:
                    rayGround = 'EXC'

            _diag.log('[15] phys %s id=%s n=%d pos=(%.2f, %.2f, %.2f) yaw=%.2f pitch=%.2f roll=%.2f spd=%.2f grounded=%s vy=%.2f normalY=%.3f groundY=%.2f targetY=%s centerH=%.2f ray=%s entityPos=%s mProvY=%s filter=%s ignoreInputs=%s started=%s', 'PLAYER' if isPlayer else 'bot', body.id, n, body.x, body.y, body.z, body.yaw, body.pitch, body.roll, body.currentSpeed, body.isGrounded, body.vy, getattr(body, 'planeNormalY', 1.0), body.groundY, '%.2f' % body.lastTargetY if hasattr(body, 'lastTargetY') else '-', body.centerHeight, rayGround, vpos, provY, vfilter, vflags, getattr(veh, 'isStarted', None) if veh is not None else None)
        except Exception:
            pass

        return


_RAM_CONTACT_INTERVAL = 0.1
_motionLog = {'total': 0}
_MOTION_LOG_TOTAL = 400
_MOTION_LOG_PER_BODY = 30

def _motion(body, kind, detail):
    """[29] motion diagnostics: what the physics did to this hull this tick. kind is one of
    moving / collision (move shortened by a hull ray) / blocked (move refused) / destroyed (a breakable object was ordered destroyed) /
    recovery (bot AI backing off) / forced-position (the position changed other than by driving). Logged on a change of kind."""
    last = getattr(body, 'motionKind', None)
    if last == kind or _diag is None:
        body.motionKind = kind
        return
    else:
        body.motionKind = kind
        n = getattr(body, '_motionLogged', 0)
        if n >= _MOTION_LOG_PER_BODY or _motionLog['total'] >= _MOTION_LOG_TOTAL:
            return
        body._motionLogged = n + 1
        _motionLog['total'] += 1
        _diag.log('[29] %s %s motion %s -> %s: %s | pos=(%.2f, %.2f, %.2f) yaw=%.2f speed=%.2f', 'PLAYER' if body.id == world.controlled_body_id else 'bot', body.id, last, kind, detail, body.x, body.y, body.z, body.yaw, body.currentSpeed)
        return


def _forced(body, detail):
    """A position change that is not driving. Always logged (separate small budget): this is the line that proves a teleport."""
    n = getattr(body, '_forcedLogged', 0)
    body.motionKind = 'forced-position'
    if _diag is None or n >= 40:
        return
    body._forcedLogged = n + 1
    _diag.log('[29] FORCED POSITION CHANGE %s %s: %s | pos=(%.2f, %.2f, %.2f) speed=%.2f recovery=%s', 'PLAYER' if body.id == world.controlled_body_id else 'bot', body.id, detail, body.x, body.y, body.z, body.currentSpeed, getattr(body, 'recovery', None))
    return


def note_recovery(body_id, phase):
    """Called by the bot AI: the recovery phase it is in (None = driving normally). Only a label for the diagnostics."""
    body = world.bodies.get(body_id)
    if body is not None:
        if phase and getattr(body, 'recovery', None) != phase:
            _motion(body, 'recovery', 'bot AI recovery phase %s' % phase)
        body.recovery = phase
    return


def _destructible_under(spaceID, body):
    """A destructible (car, fence, lamp, tree) whose top is above the hull under the centre or one of the corners:
    (height, matKind, x, z) or None. The ground samples of the hull see such tops as 'ground' - the hull used to be snapped up onto them."""
    if _destr is None:
        return
    else:
        points = [
         (0.0, 0.0)] + _corner_offsets(body.yaw, body.halfLength, body.halfWidth)
        for ox, oz in points:
            px = body.x + ox
            pz = body.z + oz
            hit = _destr.material_at(spaceID, Math.Vector3(px, body.y + 4.0, pz), Math.Vector3(px, body.y + 0.3, pz))
            if hit is None:
                continue
            point, normal, matKind = hit
            if matKind is not None and _destr._MATKIND_MIN <= int(matKind) <= _destr._MATKIND_MAX and point.y > body.y + _GROUND_SNAP_DISTANCE:
                return (point.y, int(matKind), px, pz)

        return


def _destructible_in_path(body, spaceID, dx, dz, impactSpeed):
    """Step C (destructibles): the hull is about to enter the space in front of it. Destructibles that are really in that space are broken when
    mass and speed allow; one that stays (too strong / not identified) stops the hull in front of it. Returns (dx, dz, stoppedByDestructible)."""
    import time
    travel = math.sqrt(dx * dx + dz * dz)
    if travel < 1e-06:
        return (
         dx, dz, False)
    yaw = math.atan2(dx, dz)
    try:
        done, blockDist = _destr.contact(spaceID, body.x, getattr(body, 'groundY', body.y), body.z, yaw, body.halfLength, body.halfWidth, _get_body_mass(body), impactSpeed, 'PLAYER' if body.id == world.controlled_body_id else 'bot %s' % body.id, travel, (0.25,
                                                                                                                                                                                                                                                               0.65,
                                                                                                                                                                                                                                                               1.3))
    except Exception:
        if _diag is not None:
            _diag.exception('physics: destructibles.contact')
        return (
         dx, dz, False)

    if done:
        _motion(body, 'destroyed', '%d destructible(s) ordered destroyed in the hull path; the hull keeps moving' % done)
    if blockDist is None:
        return (dx, dz, False)
    else:
        allowed = max(0.0, blockDist - 0.05)
        if allowed < travel:
            scale = allowed / travel
            _motion(body, 'blocked', 'destructible too strong / unidentified %.2f m ahead of the nose: hull stopped in front of it (move %.3f -> %.3f m)' % (blockDist, travel, allowed))
            body.currentSpeed *= scale
            return (
             dx * scale, dz * scale, True)
        return (
         dx, dz, False)


def _ram_contact(body, spaceID, impactSpeed):
    """The hull was stopped this tick: ask destructibles.ram_contact whether a breakable object is what stopped it."""
    import time
    now = time.time()
    if now < getattr(body, 'ramContactTime', 0.0):
        return 0
    else:
        body.ramContactTime = now + _RAM_CONTACT_INTERVAL
        if impactSpeed < _RAM_MIN_SPEED:
            return 0
        sign = getattr(body, 'recentSign', 1.0)
        yaw = body.yaw if sign >= 0.0 else body.yaw + math.pi
        try:
            return _destr.ram_contact(spaceID, body.x, getattr(body, 'groundY', body.y), body.z, yaw, body.halfLength, body.halfWidth, _get_body_mass(body), impactSpeed, 'PLAYER' if body.id == world.controlled_body_id else 'bot %s' % body.id, travel=impactSpeed * _TICK_PERIOD)
        except Exception:
            if _diag is not None:
                _diag.exception('physics: destructibles.ram_contact')
            return 0

        return


def blocked_time(body_id):
    """Seconds the body has been held in place while asked to move (0 when it moves freely) - used by the bot AI to recover."""
    body = world.bodies.get(body_id)
    if body is not None:
        return getattr(body, 'blockedFor', 0.0)
    else:
        return 0.0


def _update_vertical_contact(body, targetY, dt):
    # 20.12.2026: falling is gravity; upward correction is clamped to the suspension speed and NEVER
    # snaps the hull up onto a targetY that jumped (a ground-sample spike once lifted the tank metres
    # up because the old branch did body.y = targetY instantly for any drop > _GROUND_CONTACT_GAP).
    drop = body.y - targetY
    if drop > _GROUND_CONTACT_GAP:
        body.isGrounded = False
        body.vy = max(-_MAX_FALL_SPEED, min(0.0, body.vy) - _GRAVITY * dt)
        nextY = body.y + body.vy * dt
        if nextY > targetY:
            body.y = nextY
            return
        if body.vy < -5.0:
            body.currentSpeed *= 0.75
        body.y = targetY
    else:
        rate = _HEIGHT_SMOOTH_RATE if drop <= 0.0 else _HEIGHT_DOWN_SMOOTH_RATE
        step = _SUSPENSION_VERTICAL_SPEED * dt
        body.y += _clamp(-drop * min(1.0, dt * rate), -step, step)
    body.vy = 0.0
    body.isGrounded = True
    return


_nitroKeyState = [
 False]

def refreshSpeedFactor(bodyID):
    """Re-apply the temporary speed scaling of one hull (Mobility anomaly stacks x nitro Turbocharger)."""
    body = world.bodies.get(bodyID)
    if body is None:
        return
    else:
        try:
            base = getattr(body, '_speedBase', None)
            if base is None:
                base = (
                 body.fwdSpeed, body.bckwdSpeed, body.rotationSpeed)
                body._speedBase = base
            factor = 1.0
            try:
                from gui.mods.offhangar import mirny_anomalies
                factor *= mirny_anomalies.mobilityFactor(bodyID)
            except Exception:
                pass

            factor *= getattr(body, '_nitroFactor', 1.0)
            body.fwdSpeed = base[0] * factor
            body.bckwdSpeed = base[1] * factor
            body.rotationSpeed = base[2] * min(factor, 1.3)
        except Exception:
            if _diag is not None:
                _diag.exception('physics: refreshSpeedFactor')

        return


def setNitroFactor(bodyID, factor):
    """The built-in Turbocharger (nitroRamDamage): scale the hull speed while active (1.0 restores)."""
    body = world.bodies.get(bodyID)
    if body is None:
        return
    else:
        try:
            body._nitroFactor = float(factor)
        except Exception:
            if _diag is not None:
                _diag.exception('physics: setNitroFactor')

        refreshSpeedFactor(bodyID)
        return


def nitroRamFactor(bodyID):
    """Ram damage multiplier of the attacker (nitroRamDamage doubles the damage caused by ramming)."""
    body = world.bodies.get(bodyID)
    if body is not None and getattr(body, '_nitroFactor', 1.0) > 1.0:
        return 2.0
    else:
        return 1.0


def getSpeed(bodyID):
    """Current (signed) speed of a simulated hull in m/s: feeds PlayerAvatar.getOwnVehicleSpeeds so
    the battle HUD speedometer and the damage panel show live values (the native Vehicle.speedInfo
    stays zero because the offline hulls move through _apply, not the client physics)."""
    body = world.bodies.get(bodyID)
    if body is None:
        return 0.0
    try:
        return float(body.currentSpeed)
    except Exception:
        return 0.0


def getMaxSpeed(bodyID):
    body = world.bodies.get(bodyID)
    if body is None:
        return 0.0
    try:
        return float(max(body.fwdSpeed, body.bckwdSpeed))
    except Exception:
        return 0.0


def _pollNitroKey():
    """X key (CommandMapping.CMD_CM_VEHICLE_SWITCH_AUTOROTATION - the native nitro slot key of
    HWConsumablesPanel._genKey) fires the built-in Turbocharger. Edge triggered; the equipment cooldown
    makes a double delivery (panel + this poll) harmless."""
    try:
        import Keys
        down = BigWorld.isKeyDown(getattr(Keys, 'KEY_X', -1))
    except Exception:
        return

    try:
        if down and not _nitroKeyState[0]:
            from gui.mods.offhangar import event
            event.handleNitroKey()
    except Exception:
        if _diag is not None:
            _diag.exception('physics: nitro key')

    _nitroKeyState[0] = down
    try:
        from gui.mods.offhangar import event, mirny_equipment
        mirny_equipment._syncNitro(event.currentMirnyEquipment())
    except Exception:
        pass

    return


def _tick():
    global _tickCallbackID
    dt = _TICK_PERIOD
    try:
        player = BigWorld.player() if BigWorld is not None else None
        spaceID = getattr(player, 'spaceID', None) if player is not None else None
        if player is not None and getattr(player, 'isOffline', False) and world.controlled_body_id:
            _pollNitroKey()
            controlled = world.bodies.get(world.controlled_body_id)
            if controlled is not None:
                forward = 0
                rotation = 0
                try:
                    import CommandMapping
                    cmdMap = CommandMapping.g_instance
                    fwdSpec = getattr(CommandMapping, 'CMD_MOVE_FORWARD_SPEC', CommandMapping.CMD_MOVE_FORWARD)
                    if cmdMap.isActive(CommandMapping.CMD_MOVE_FORWARD) or cmdMap.isActive(fwdSpec):
                        forward = 1
                    elif cmdMap.isActive(CommandMapping.CMD_MOVE_BACKWARD):
                        forward = -1
                    if cmdMap.isActive(CommandMapping.CMD_ROTATE_LEFT):
                        rotation = -1
                    elif cmdMap.isActive(CommandMapping.CMD_ROTATE_RIGHT):
                        rotation = 1
                except Exception:
                    pass

                if forward == 0 and rotation == 0:
                    try:
                        import Keys
                        if BigWorld.isKeyDown(Keys.KEY_W):
                            forward += 1
                        if BigWorld.isKeyDown(Keys.KEY_S):
                            forward -= 1
                        if BigWorld.isKeyDown(Keys.KEY_A):
                            rotation -= 1
                        if BigWorld.isKeyDown(Keys.KEY_D):
                            rotation += 1
                        if forward > 1:
                            forward = 1
                        if forward < -1:
                            forward = -1
                        if rotation > 1:
                            rotation = 1
                        if rotation < -1:
                            rotation = -1
                    except Exception:
                        pass

                if not battle_period_active():
                    forward = 0
                    rotation = 0
                else:
                    try:
                        from gui.mods.offhangar import fx as _fx
                        forward, rotation = _fx.limitControl(forward, rotation)
                    except Exception:
                        pass

                controlled.forward = forward
                controlled.rotation = rotation
        if not battle_period_active():
            for other in world.bodies.values():
                other.forward = 0
                other.rotation = 0

        for body in list(world.bodies.values()):
            isDead = False
            if body.vehicleRef is not None:
                veh = body.vehicleRef()
                if veh is None:
                    world.bodies.pop(body.id, None)
                    continue
                try:
                    if getattr(veh, 'isStarted', False) and not veh.isAlive():
                        isDead = True
                except Exception:
                    isDead = False

            if isDead:
                if body.id not in _deadIds:
                    _deadIds.add(body.id)
                    body.dead = True
                    set_vstate(body.id, 'DYING', 'entity reports the vehicle is not alive (body kept: player / hull settling)')
                    life_log('VEHICLE DEATH', body.id, 'physics tick saw isAlive() == False', hullPos=(round(body.x, 1), round(body.y, 1), round(body.z, 1)))
                body.forward = 0
                body.rotation = 0
                body.currentSpeed = 0.0
                body.currentRotationSpeed = 0.0
                if spaceID is not None:
                    fallbackY = getattr(body, 'groundY', body.y)
                    groundY = _get_ground_height(spaceID, body.x, body.z, fallbackY, body.id)
                    if groundY is None:
                        groundY = fallbackY
                    _update_vertical_contact(body, groundY + _GROUND_OFFSET, dt)
                    body.groundY = groundY
                _apply(body)
                continue
            if getattr(body, 'remote', False):
                body.forward = 0
                body.rotation = 0
                _apply(body)
                continue
            _update_speed_smoothing(body, dt)
            startX, startY, startZ = body.x, body.y, body.z
            speedNow = abs(body.currentSpeed)
            body.recentSpeed = max(speedNow, getattr(body, 'recentSpeed', 0.0) * max(0.0, 1.0 - dt / 0.5))
            if speedNow > 0.2:
                body.recentSign = 1.0 if body.currentSpeed > 0.0 else -1.0
            impactSpeed = body.recentSpeed
            blocked = False
            prevYaw = body.yaw
            if body.currentRotationSpeed:
                body.yaw += body.currentRotationSpeed * dt
            dx = 0.0
            dz = 0.0
            if abs(body.currentSpeed) > 0.0001:
                dx = math.sin(body.yaw) * body.currentSpeed * dt
                dz = math.cos(body.yaw) * body.currentSpeed * dt
            if dx or dz or body.yaw != prevYaw:
                vcBefore = (
                 dx, dz, body.yaw)
                dx, dz = _vehicle_collision(body, prevYaw, dx, dz)
                if (dx, dz, body.yaw) != vcBefore:
                    blocked = True
                    _motion(body, 'collision', 'VEHICLE collision handled (move %.3f -> %.3f m, yaw rollback=%s)' % (
                     math.sqrt(vcBefore[0] ** 2 + vcBefore[1] ** 2), math.sqrt(dx * dx + dz * dz), body.yaw != vcBefore[2]))
            if (dx or dz) and spaceID is not None and _destr is not None and body.recentSpeed >= 0.12:
                dx, dz, hitDestr = _destructible_in_path(body, spaceID, dx, dz, impactSpeed)
                if hitDestr:
                    blocked = True
            if (dx or dz) and spaceID is not None:
                fullLen = math.sqrt(dx * dx + dz * dz)
                dx, dz = _resolve_horizontal_collision(spaceID, body, dx, dz)
                if math.sqrt(dx * dx + dz * dz) < fullLen - 0.0001:
                    blocked = True
                    veh = getattr(body, 'hullHitVehicle', None)
                    if veh:
                        _motion(body, 'collision', 'hull ray hit VEHICLE %s, %.2f m ahead (move %.3f -> %.3f m)' % (veh[0], veh[1], fullLen, math.sqrt(dx * dx + dz * dz)))
                    else:
                        _motion(body, 'collision', 'hull ray hit static geometry, move %.3f -> %.3f m' % (fullLen, math.sqrt(dx * dx + dz * dz)))
            body.x += dx
            body.z += dz
            if spaceID is not None:
                targetY, targetPitch, targetRoll = _sample_corners_and_tilt(spaceID, body, dt)
                if not hasattr(body, 'groundY'):
                    body.groundY = targetY
                prevNY = getattr(body, 'prevNormalY', 1.0)
                newNY = body.planeNormalY
                limitNY = getattr(body, 'minPlaneNormalY', None)
                if limitNY and (dx or dz) and targetY > body.groundY + _GROUND_CONTACT_GAP:
                    if newNY < limitNY and newNY < prevNY - 0.001:
                        _log_slope(body, 'REJECTED', newNY, prevNY, limitNY, dx, dz, body.yaw - prevYaw)
                        body.x -= dx
                        body.z -= dz
                        dx = 0.0
                        dz = 0.0
                        body.currentSpeed = 0.0
                        blocked = True
                        targetY, targetPitch, targetRoll = _sample_corners_and_tilt(spaceID, body, dt)
                    elif newNY < limitNY:
                        _log_slope(body, 'accepted (already steeper, not getting worse)', newNY, prevNY, limitNY, dx, dz, body.yaw - prevYaw)
                body.prevNormalY = body.planeNormalY
                dx, dz, climbBlocked = _limit_climb_angle(body, dx, dz, targetY)
                if climbBlocked:
                    blocked = True
                    targetY, targetPitch, targetRoll = _sample_corners_and_tilt(spaceID, body, dt)
                if not blocked and body.isGrounded and targetY - body.y > _GROUND_SNAP_DISTANCE and _destr is not None:
                    under = _destructible_under(spaceID, body)
                    if under is not None:
                        _motion(body, 'blocked', 'ground rose %.2f m onto a destructible (matKind %s, top %.2f at %.1f, %.1f): hull held instead of lifted' % (
                         targetY - body.y, under[1], under[0], under[2], under[3]))
                        body.x -= dx
                        body.z -= dz
                        body.yaw = prevYaw
                        dx = 0.0
                        dz = 0.0
                        body.currentSpeed = 0.0
                        blocked = True
                        targetY, targetPitch, targetRoll = _sample_corners_and_tilt(spaceID, body, dt)
                        if targetY - body.y > _GROUND_SNAP_DISTANCE:
                            targetY = body.y + _GROUND_SNAP_DISTANCE * 0.5
                            body.groundY = min(getattr(body, 'groundY', body.y), body.y)
                if blocked and _destr is not None:
                    if _ram_contact(body, spaceID, impactSpeed):
                        _motion(body, 'destroyed', 'breakable object ordered destroyed; hull keeps its place and %.0f%% of the impact speed' % 70)
                        body.currentSpeed = getattr(body, 'recentSign', 1.0) * min(impactSpeed * 0.7, body.fwdSpeed if body.currentSpeed >= 0 else body.bckwdSpeed)
                        body.blockedFor = 0.0
                if blocked and body.blockedFor >= 1.3 and _destr is not None:
                    if _ram_contact(body, spaceID, impactSpeed):
                        blocked = False
                        speedForPass = body.currentSpeed if abs(body.currentSpeed) >= 0.5 else 0.5 * getattr(body, 'recentSign', 1.0)
                        body.currentSpeed = speedForPass
                        dx = math.sin(body.yaw) * speedForPass * dt
                        dz = math.cos(body.yaw) * speedForPass * dt
                        body.blockedFor = 0.0
                _update_destructible_ramming(body, spaceID, dt, dx, dz, impactSpeed, blocked)
                if blocked and (body.forward or body.rotation):
                    body.blockedFor = getattr(body, 'blockedFor', 0.0) + dt
                else:
                    body.blockedFor = max(0.0, getattr(body, 'blockedFor', 0.0) - dt * 2.0)
                _update_vertical_contact(body, targetY, dt)
                if body.isGrounded:
                    pitchError = targetPitch - body.pitch
                    rollError = targetRoll - body.roll
                    body.pitch += pitchError * min(1.0, dt * _TILT_SMOOTH_RATE)
                    body.roll += rollError * min(1.0, dt * _TILT_SMOOTH_RATE)
                body.groundY = targetY
                body.lastTargetY = targetY
            moved = math.sqrt((body.x - startX) ** 2 + (body.z - startZ) ** 2)
            allowed = max(speedNow, abs(body.currentSpeed)) * dt * 1.5 + 0.05
            if moved > allowed + 0.3:
                _forced(body, 'horizontal displacement %.2f m in one tick, driving allows %.2f m' % (moved, allowed))
            elif body.isGrounded and abs(body.y - startY) > 1.5:
                _forced(body, 'vertical displacement %.2f m in one tick on the ground' % (body.y - startY))
            elif blocked:
                if getattr(body, 'motionKind', None) not in ('collision', 'blocked',
                                                             'destroyed'):
                    _motion(body, 'blocked', 'move refused by the slope / climb check')
            else:
                _motion(body, 'moving' if moved > 0.002 else 'idle', 'free movement')
            _update_track_scroll(body, dt)
            _apply(body)
            _sample_diag(body, spaceID)

    except Exception:
        _crash_log('tick OUTER FAILED')
        import traceback
        _crash_log(traceback.format_exc())

    if BigWorld is not None:
        try:
            _tickCallbackID = BigWorld.callback(dt, _tick)
        except Exception:
            _tickCallbackID = None
