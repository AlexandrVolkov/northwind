using Godot;
using System.Buffers.Binary;
namespace Northwind;

// C167: local target selection around a site; movement and strikes still use the original unit brain.
public sealed partial class Skirmish
{
    // Chosen by Codex, awaiting the user: three seconds without a hit; twelve cells from home.
    public const double LegendHitGraceSeconds = 3;
    public const int LegendFarCells = 12;
    private bool LegendRecentHit(LocalLegend site) => site.WasHit
        && _legendTicks - site.LastHitTick <= (long)Math.Ceiling(LegendHitGraceSeconds * Rules.TicksPerSecond);
    private LocalLegend? LegendSite(SkirmishActor actor) => actor.LegendName == null ? null : _legends?.FirstOrDefault(s => ReferenceEquals(s.Actor, actor));
    /// <summary>01.01.2027 (Alexandr: «птицы местных легенд не трогают, также как и звери в лесу»): the beasts and the birds and the legends leave one another alone.</summary>
    private bool WildOne(SkirmishActor? a) => a is { LegendName: null } && (a.Source.TemplateFile == FaunaFile || IsBird(a));
    private bool LegendCandidate(SkirmishActor actor, SkirmishActor other) => other != actor && other.Alive && !other.Removed && !WildOne(other)
        && !other.Scenery && !IsGroundItem(other) && !IsContainer(other) && !IsCaptive(other)
        && ((BitConverter.ToUInt32(actor.Parameters, 0x74) >> (other.Record[0x0d] & 3)) & 1) != 0;
    private bool LegendTurn(SkirmishActor actor)
    {
        var site = LegendSite(actor); if (site == null) return false;
        HealLegend(site, actor);   // 31.12: the leader's 90E9 healing
        _returnTable = null;
        actor.Parameters[0x71] = checked((byte)_legendAttack); // The native reach gate sees the same strength as the strike.
        FirstTurn(actor); bool recent = LegendRecentHit(site);
        var aggressor = recent ? Find(site.LastAttacker) : null;
        if (aggressor != null && !LegendCandidate(actor, aggressor)) aggressor = null;
        if (recent && site.Returning) { site.Returning = false; site.HealOnReturn = false; StopLegend(actor); }
        int distance = Apart(actor.Cell, site.Home);
        if (!recent && !site.Returning && !site.Square.HasPoint(actor.Cell))
        {
            site.Returning = true; site.HealOnReturn = distance > LegendFarCells; StopLegend(actor);
        }
        if (site.Returning)
        {
            if (site.Square.HasPoint(actor.Cell) && !InStep(actor))
            {
                site.Returning = false; if (site.HealOnReturn) actor.Health = actor.MaxHealth;
                site.HealOnReturn = false; StopLegend(actor);
            }
            else
            {
                if (!actor.Stepping && (actor.Goal == null || (actor.Record[0x14] & 0x47) == 0))
                    foreach (var cell in LegendHomeCells(site))
                        if (OrderMove(actor, cell, 0)) break;
                OriginalBrainUpdate(actor); return true;
            }
        }
        var target = aggressor ?? Actors.Where(a => LegendCandidate(actor, a) && site.Square.HasPoint(a.Cell))
            .OrderBy(a => Apart(actor.Cell, a.Cell)).ThenBy(a => a.Id).FirstOrDefault();
        if (target == null)
        {
            // A walk of its own square (01.01.2027) may take a while; any other walk, or one that did not end in time, stops as before.
            if (actor.Target != 0 || (actor.Goal != null || actor.Route.Count != 0) && !(_legendLife && _legendTicks <= site.WalkEnds)) StopLegend(actor);
            LegendWander(site, actor);   // 01.01.2027: a calm legend walks its square
            OriginalBrainUpdate(actor);
            return true;
        }
        if (actor.Target != target.Id || BitConverter.ToUInt32(actor.Record, 0x1c) != target.Id
            || (actor.Record[0x14] & 0x47) == 0) // A native handler may return to idle while retaining +1C; resume the chase order.
        {
            actor.Target = target.Id; actor.Goal = null; actor.ResumeGoal = null;
            BinaryPrimitives.WriteUInt32LittleEndian(actor.Record.AsSpan(0x1c), target.Id); WriteOrder(actor, 0x50);
        }
        OriginalBrainUpdate(actor); return true;
    }
    private void StopLegend(SkirmishActor actor) { Halt(actor); actor.Route.Clear(); }
    private bool LegendMayEnter(SkirmishActor actor, Vector2I cell) => LegendSite(actor) is not { } site
        || site.Returning || LegendRecentHit(site) || site.Square.HasPoint(cell);
    private uint LegendTacticalMask(byte owner, SkirmishActor? seeker, uint ordinary)
    {
        if (!LegendTracking) return ordinary;
        return owner == LegendOwner ? (1u << Diplomacy.Count) - 1 : WildOne(seeker) ? ordinary & ~(1u << LegendOwner) : ordinary | 1u << LegendOwner;
    }
    private bool LegendSearchIgnores(SkirmishActor? seeker, SkirmishActor candidate)
    {
        if (seeker == null) return false;
        if (WildOne(seeker) && candidate.LegendName != null && IsLocalLegend(candidate)) return true;   // 01.01.2027
        if (LegendSite(seeker) is not { } site) return false;
        if (site.Returning || !LegendCandidate(seeker, candidate)) return true;
        // The native moving search must not replace the current aggressor with a passer-by.
        if (LegendRecentHit(site) && Find(site.LastAttacker) is { } aggressor && LegendCandidate(seeker, aggressor))
            return candidate != aggressor;
        return !site.Square.HasPoint(candidate.Cell);
    }
    private static IEnumerable<Vector2I> LegendHomeCells(LocalLegend site) =>
        from y in Enumerable.Range(site.Square.Position.Y, site.Square.Size.Y)
        from x in Enumerable.Range(site.Square.Position.X, site.Square.Size.X)
        let cell = new Vector2I(x, y) orderby Apart(cell, site.Home), y, x select cell;
    private byte LegendEffectStrength(byte ordinary) => LegendTracking && ActorOf(_legendDamageSource) is { LegendName: not null } ? checked((byte)_legendAttack) : ordinary;
    private byte? LegendStrike(SkirmishActor actor) => LegendTracking && actor.LegendName != null ? checked((byte)_legendAttack) : null;
}
