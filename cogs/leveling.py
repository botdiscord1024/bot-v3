import builtins
import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime
import random
from utils import load, save, ok, err, info, medal

# ── XP Helpers ─────────────────────────────────────────────
def xp_for_level(level):
    return 5 * (level ** 2) + 50 * level + 100

def total_xp_for_level(level):
    return sum(xp_for_level(i) for i in range(level))

def get_level(xp):
    level = 0
    while xp >= total_xp_for_level(level + 1):
        level += 1
        if level > 500: break
    return level

def xp_progress(xp):
    level = get_level(xp)
    cur = xp - total_xp_for_level(level)
    needed = xp_for_level(level)
    return level, cur, needed

def bar(cur, total, length=12):
    filled = round((cur / total) * length) if total > 0 else 0
    return "█" * filled + "░" * (length - filled)

XP_CD = {}  # cooldowns

class Leveling(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def add_xp(self, message):
        uid = str(message.author.id)
        gid = str(message.guild.id)
        now = datetime.now()
        key = f"{gid}:{uid}"
        if key in XP_CD and (now - XP_CD[key]).seconds < 60:
            return
        XP_CD[key] = now
        levels = load('levels.json')
        levels.setdefault(gid, {})
        entry = levels[gid].get(uid, {'xp': 0, 'name': message.author.display_name})
        old_level = get_level(entry['xp'])
        entry['xp'] += random.randint(15, 25)
        entry['name'] = message.author.display_name
        new_level = get_level(entry['xp'])
        levels[gid][uid] = entry
        save('levels.json', levels)
        if hasattr(__builtins__, "refresh_bot_cache"): builtins.refresh_bot_cache()
        if new_level > old_level:
            cfg = load('config.json').get(gid, {})
            ch = self.bot.get_channel(cfg.get('level_channel')) or message.channel
            em = discord.Embed(title="🎉 Level Up!", description=f"{message.author.mention} reached **Level {new_level}**! 🚀", color=discord.Color.gold())
            em.set_thumbnail(url=message.author.display_avatar.url)
            lv, cur, needed = xp_progress(entry['xp'])
            em.add_field(name="Progress", value=f"`{bar(cur, needed)}` {cur}/{needed} XP")
            if ch: await ch.send(embed=em)
            lr = load('levelroles.json').get(gid, {})
            role_id = lr.get(str(new_level))
            if role_id:
                role = message.guild.get_role(role_id)
                if role:
                    try: await message.author.add_roles(role)
                    except: pass

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not message.guild: return
        await self.add_xp(message)

    # ── /rank ─────────────────────────────────────────────
    @app_commands.command(name="rank", description="View your or someone's rank")
    @app_commands.describe(member="Who to check")
    async def rank(self, interaction: discord.Interaction, member: discord.Member = None):
        member = member or interaction.user
        gid, uid = str(interaction.guild.id), str(member.id)
        levels = load('levels.json')
        entry = levels.get(gid, {}).get(uid, {'xp': 0})
        xp = entry['xp']
        level, cur, needed = xp_progress(xp)
        guild_data = levels.get(gid, {})
        sorted_users = sorted(guild_data.items(), key=lambda x: x[1]['xp'], reverse=True)
        rank_pos = next((i+1 for i,(id,_) in enumerate(sorted_users) if id == uid), '?')
        em = discord.Embed(color=member.color or discord.Color.purple())
        em.set_author(name=f"{member.display_name}'s Rank", icon_url=member.display_avatar.url)
        em.add_field(name="🏆 Rank",  value=f"#{rank_pos}")
        em.add_field(name="⭐ Level", value=f"**{level}**")
        em.add_field(name="✨ XP",    value=f"{xp:,}")
        em.add_field(name="📊 Progress", value=f"`{bar(cur, needed)}` {cur}/{needed} XP", inline=False)
        em.set_thumbnail(url=member.display_avatar.url)
        await interaction.response.send_message(embed=em)

    # ── /leaderboard ──────────────────────────────────────
    @app_commands.command(name="leaderboard", description="Show the level leaderboard")
    async def leaderboard(self, interaction: discord.Interaction):
        gid = str(interaction.guild.id)
        levels = load('levels.json')
        guild_data = levels.get(gid, {})
        if not guild_data:
            return await interaction.response.send_message(embed=err("No level data yet!"))
        sorted_users = sorted(guild_data.items(), key=lambda x: x[1]['xp'], reverse=True)[:10]
        em = discord.Embed(title="⭐ Level Leaderboard", color=discord.Color.gold())
        desc = ""
        for i, (uid, data) in enumerate(sorted_users):
            level = get_level(data['xp'])
            desc += f"{medal(i)} **{data['name']}** — Level {level} ({data['xp']:,} XP)\n"
        em.description = desc
        await interaction.response.send_message(embed=em)

    # ── /setlevelchannel ──────────────────────────────────
    @app_commands.command(name="setlevelchannel", description="Set channel for level-up messages")
    @app_commands.describe(channel="The channel")
    @app_commands.default_permissions(administrator=True)
    async def setlevelchannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        cfg = load('config.json')
        cfg.setdefault(str(interaction.guild.id), {})['level_channel'] = channel.id
        save('config.json', cfg)
        await interaction.response.send_message(embed=ok("Level Channel Set!", f"Level-up messages → {channel.mention}"))

    # ── /levelrole ────────────────────────────────────────
    @app_commands.command(name="levelrole", description="Manage level roles")
    @app_commands.describe(action="add / remove / list", level="Level number", role="Role to give")
    @app_commands.default_permissions(administrator=True)
    async def levelrole(self, interaction: discord.Interaction, action: str, level: int = None, role: discord.Role = None):
        gid = str(interaction.guild.id)
        lr = load('levelroles.json')
        lr.setdefault(gid, {})
        if action == 'add':
            if not level or not role:
                return await interaction.response.send_message(embed=err("Provide level and role!"))
            lr[gid][str(level)] = role.id
            save('levelroles.json', lr)
            await interaction.response.send_message(embed=ok(f"Level Role Set!", f"{role.mention} given at **Level {level}**"))
        elif action == 'remove':
            if not level:
                return await interaction.response.send_message(embed=err("Provide a level!"))
            if lr[gid].pop(str(level), None):
                save('levelroles.json', lr)
                await interaction.response.send_message(embed=ok("Removed!"))
            else:
                await interaction.response.send_message(embed=err("No role for that level!"))
        elif action == 'list':
            if not lr[gid]:
                return await interaction.response.send_message(embed=info("Level Roles", "No level roles set!"))
            em = discord.Embed(title="🎭 Level Roles", color=discord.Color.purple())
            desc = ""
            for lvl, rid in sorted(lr[gid].items(), key=lambda x: int(x[0])):
                role_obj = interaction.guild.get_role(rid)
                desc += f"Level **{lvl}** → {role_obj.mention if role_obj else f'<@&{rid}>'}\n"
            em.description = desc
            await interaction.response.send_message(embed=em)
        else:
            await interaction.response.send_message(embed=err("Use `add`, `remove`, or `list`"))

    # ── /setxp ────────────────────────────────────────────
    @app_commands.command(name="setxp", description="Set XP for a member (Admin)")
    @app_commands.describe(member="Target member", xp="XP amount")
    @app_commands.default_permissions(administrator=True)
    async def setxp(self, interaction: discord.Interaction, member: discord.Member, xp: int):
        gid, uid = str(interaction.guild.id), str(member.id)
        levels = load('levels.json')
        levels.setdefault(gid, {})
        entry = levels[gid].get(uid, {'xp': 0, 'name': member.display_name})
        entry['xp'] = max(0, xp)
        entry['name'] = member.display_name
        levels[gid][uid] = entry
        save('levels.json', levels)
        if hasattr(__builtins__, "refresh_bot_cache"): builtins.refresh_bot_cache()
        await interaction.response.send_message(embed=ok("XP Set!", f"{member.mention} → **{xp:,} XP** (Level {get_level(xp)})"))

    # ── /resetxp ──────────────────────────────────────────
    @app_commands.command(name="resetxp", description="Reset XP for a member (Admin)")
    @app_commands.describe(member="Target member")
    @app_commands.default_permissions(administrator=True)
    async def resetxp(self, interaction: discord.Interaction, member: discord.Member):
        gid, uid = str(interaction.guild.id), str(member.id)
        levels = load('levels.json')
        if levels.get(gid, {}).pop(uid, None):
            save("levels.json", levels)
            if hasattr(builtins, "refresh_bot_cache"): builtins.refresh_bot_cache()
            await interaction.response.send_message(embed=ok(f"Reset XP for {member.display_name}"))
        else:
            await interaction.response.send_message(embed=err("No data found!"))

async def setup(bot):
    await bot.add_cog(Leveling(bot))
