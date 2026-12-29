using Godot;
using Northwind;
using Northwind.Remake;

public partial class TestRunner
{
    // The same core departure/arrival transactions used by C157; no teleport or empty-player map.
    // A target-map trial starts after the last arrival, not after a simulated walk across the campaign.
    private sealed class HostileCampaignWorld : IDisposable
    {
        public Skirmish Battle { get; private set; } = null!;
        public List<int> Route { get; } = [];
        private string? _file;

        public HostileCampaignWorld(int targetMap, bool hostile)
        {
            int owner = targetMap == 7 ? 1 : targetMap == 9 ? 2 : 0;
            var episode = CampaignEpisode.Load();
            var start = episode.HeroPlace(owner);
            var target = episode.PlaceOf(targetMap) ?? throw new InvalidDataException("C160 map outside campaign");
            var previous = new Dictionary<(int X, int Y), ((int X, int Y) From, int Direction)> { [start] = (start, -1) };
            var queue = new Queue<(int X, int Y)>(); queue.Enqueue(start);
            while (queue.TryDequeue(out var at) && !previous.ContainsKey(target))
            {
                for (int d = 0; d < 8; d += 2)
                {
                    var step = OriginalCampaignExit.Steps[d]; var next = (X: at.X + step.Item1, Y: at.Y + step.Item2);
                    if (episode.MapAt(next.X, next.Y) == 0 || previous.ContainsKey(next)) continue;
                    previous[next] = (at, d); queue.Enqueue(next);
                }
            }
            if (!previous.ContainsKey(target)) throw new InvalidDataException("C160 no campaign route");
            var path = new List<((int X, int Y) To, int Direction)>();
            for (var at = target; at != start; at = previous[at].From) path.Add((at, previous[at].Direction));
            path.Reverse();
            try
            {
                Battle = Fresh(episode.MapAt(start.X, start.Y), owner);
                Route.Add(MapAssets.Current);
                if (path.Count == 0) return;
                _file = Skirmish.TempFile();
                var campaign = new CampaignState { PlaceX = (byte)start.X, PlaceY = (byte)start.Y, Player = (byte)owner, State = 2 };
                var here = start;
                Battle.CampaignFile = _file; Battle.CampaignPlace = ((byte)here.X, (byte)here.Y);
                Battle.TakeFreeRegions(campaign.Regions); campaign.Participants = Battle.ParticipantCount;
                WriteCampaign(campaign);
                foreach (var hop in path)
                {
                    ApplyRemakeWorldPolicyForHostility(Battle, hostile);
                    var arrival = OriginalCampaignExit.Arrival(hop.Direction, here.X, here.Y,
                        (uint)Battle.Hero.Position.X, (uint)Battle.Hero.Position.Y);
                    if (arrival.PlaceX != hop.To.X || arrival.PlaceY != hop.To.Y) throw new InvalidDataException("C160 exit chose another place");
                    var dos = new FileSaveDos(_file);
                    bool departed;
                    try { departed = Battle.Depart((byte)hop.To.X, (byte)hop.To.Y, arrival.X, arrival.Y, dos); }
                    finally { dos.Close(); }
                    if (!departed) throw new InvalidDataException("C160 real departure failed");
                    campaign.Snapshot(Battle.CampaignParticipants(), Battle.CampaignArmyStates(), (byte)here.X, (byte)here.Y, Battle.CampaignObjects);
                    campaign.State = 1;
                    var items = Battle.ItemState(); var forged = Battle.SmithyState(); var taught = Battle.SkillState();
                    int tribute = Battle.TributeWait; var clock = Battle.Clock;
                    var leftBattle = Battle; Battle = null!; leftBattle.Dispose();
                    Battle = Fresh(episode.MapAt(hop.To.X, hop.To.Y), owner);
                    campaign.PlaceX = (byte)hop.To.X; campaign.PlaceY = (byte)hop.To.Y;
                    Battle.CampaignPlace = (campaign.PlaceX, campaign.PlaceY); Battle.CampaignFile = _file;
                    Battle.TakeFreeRegions(campaign.Regions); WriteCampaign(campaign);
                    Battle.ArrivalFile = File.ReadAllBytes(_file); Battle.ArrivalPlace = (campaign.PlaceX, campaign.PlaceY);
                    dos = new FileSaveDos(_file);
                    List<SkirmishActor> arrived;
                    try { arrived = Battle.FirstArrival(campaign.PlaceX, campaign.PlaceY, dos, clock); }
                    finally { dos.Close(); }
                    if (!arrived.Any(a => a.Hero && a.Alive) || !Battle.HasPlayer) throw new InvalidDataException("C160 arrival has no living player");
                    Battle.TakeItemState(items); Battle.TakeSmithyState(forged); Battle.TakeSkillState(taught); Battle.TakeTributeWait(tribute);
                    Route.Add(MapAssets.Current); campaign.State = 2; here = hop.To;
                }
            }
            catch { Dispose(); throw; }
        }

        private Skirmish Fresh(int map, int owner)
        {
            MapAssets.Current = map;
            var scenario = GameData.Read<ScenarioData>(MapAssets.Path("scenario.json"));
            var rules = SkirmishMain.CampaignRules(scenario, owner); RemakeDirector.Rules(rules);
            rules.AiLevel = Math.Min(10, 1 + Route.Count); rules.TestMode = false;
            var battle = new Skirmish(GameData.Read<MapData>(MapAssets.Path("map.json")), scenario,
                GameData.Read<TemplatesData>("res://assets/imported/templates.json"), rules)
                { ImprovedAi = true, FrameBudgetMs = 0, SearchTimeLimitMs = 0 };
            SkirmishMain.StartTweaks(battle); return battle;
        }

        private void WriteCampaign(CampaignState campaign)
        {
            var dos = new FileSaveDos(_file!);
            try { campaign.Write(dos); } finally { dos.Close(); }
        }

        public void Dispose()
        {
            Battle?.Dispose(); if (_file != null) File.Delete(_file);
        }
    }
}
