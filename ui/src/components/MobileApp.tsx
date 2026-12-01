// The phone layout (Android, or any narrow window): one screen at a time with tabs at the bottom, instead of
// the three panels side by side. Same store, same actions, same components as the desktop window.
import { useEffect, useState } from 'react';
import {
  ActionIcon, Badge, Button, Group, Menu, Switch, Text, UnstyledButton, useMantineColorScheme,
} from '@mantine/core';
import {
  IconActivity, IconAdjustmentsHorizontal, IconBook, IconBrandGmail, IconBriefcase, IconBug, IconChartBar,
  IconDotsVertical, IconDownload, IconFileDescription, IconInfoCircle, IconMoon, IconPlayerStopFilled,
  IconRefresh, IconRocket, IconSearch, IconSend, IconSettings, IconSun, IconVolume, IconVolumeOff, IconWorld,
} from '@tabler/icons-react';
import {
  autoDraft, checkUpdate, findJobs, openAbout, openCoverage, openPlace, openReport, openSettings, setAutorun, setPrefs,
  stopRun, updateNow,
} from '../actions';
import { setSoundsEnabled, sound } from '../sounds';
import { busy, useApp } from '../store';
import { Logo } from './Logo';
import { Sidebar } from './Sidebar';
import { JobList } from './JobList';
import { JobDetail } from './JobDetail';
import { ActivityLog } from './ActivityLog';

type Tab = 'search' | 'jobs' | 'job' | 'activity';

const TABS: { id: Tab; label: string; icon: typeof IconSearch }[] = [
  { id: 'search', label: 'Filter', icon: IconAdjustmentsHorizontal },
  { id: 'jobs', label: 'Jobs', icon: IconBriefcase },
  { id: 'job', label: 'Job', icon: IconFileDescription },
  { id: 'activity', label: 'Activity', icon: IconActivity },
];

function MobileMenu() {
  const autorun = useApp((s) => s.autorun);
  const prefs = useApp((s) => s.prefs);
  const update = useApp((s) => s.update);
  const platform = useApp((s) => s.boot?.platform);
  const { colorScheme, setColorScheme } = useMantineColorScheme();
  const dark = colorScheme !== 'light';
  const phone = platform === 'Android';

  return (
    <Menu shadow="lg" width={260} position="bottom-end">
      <Menu.Target>
        <ActionIcon variant="subtle" color="gray" size="xl" aria-label="Menu"><IconDotsVertical size={22} /></ActionIcon>
      </Menu.Target>
      <Menu.Dropdown>
        <Menu.Item closeMenuOnClick={false}>
          <Switch checked={autorun === 'on'} onChange={(e) => void setAutorun(e.currentTarget.checked)}
            label="Auto-run every 30 minutes" size="sm" />
        </Menu.Item>
        {update && (
          <Menu.Item leftSection={<IconDownload size={16} />} onClick={() => void updateNow()}>
            Get version {update.latest}</Menu.Item>
        )}
        <Menu.Divider />
        <Menu.Item leftSection={<IconBrandGmail size={16} />} onClick={() => void openPlace('gmail')}>Gmail drafts</Menu.Item>
        <Menu.Item leftSection={<IconChartBar size={16} />} onClick={() => void openPlace('tracker')}>
          Tracker (every job handled)</Menu.Item>
        {!phone && (
          <Menu.Item leftSection={<IconFileDescription size={16} />} onClick={() => void openPlace('cvs')}>
            My CVs and cover letters</Menu.Item>
        )}
        <Menu.Item leftSection={<IconWorld size={16} />} onClick={openCoverage}>What Job Hunter searches</Menu.Item>
        <Menu.Divider />
        <Menu.Item leftSection={<IconSettings size={16} />} onClick={openSettings}>Settings and keys</Menu.Item>
        <Menu.Item leftSection={dark ? <IconSun size={16} /> : <IconMoon size={16} />}
          onClick={() => {
            const next = dark ? 'light' : 'dark';
            setColorScheme(next);
            void setPrefs({ theme: next });
          }}>{dark ? 'Light theme' : 'Dark theme'}</Menu.Item>
        <Menu.Item leftSection={prefs.sounds ? <IconVolumeOff size={16} /> : <IconVolume size={16} />}
          onClick={() => {
            const on = !prefs.sounds;
            setSoundsEnabled(on);
            if (on) sound.tap();
            void setPrefs({ sounds: on });
          }}>{prefs.sounds ? 'Sounds off' : 'Sounds on'}</Menu.Item>
        <Menu.Divider />
        <Menu.Item leftSection={<IconRocket size={16} />}
          onClick={() => useApp.getState().set({ selected: null, opened: Date.now() })}>Getting started</Menu.Item>
        <Menu.Item leftSection={<IconBook size={16} />} onClick={() => void openPlace('guide')}>User guide</Menu.Item>
        <Menu.Item leftSection={<IconBug size={16} />} onClick={openReport}>Report a problem</Menu.Item>
        <Menu.Item leftSection={<IconRefresh size={16} />} onClick={() => void checkUpdate(false)}>
          Check for updates</Menu.Item>
        <Menu.Item leftSection={<IconInfoCircle size={16} />} onClick={openAbout}>About Job Hunter</Menu.Item>
      </Menu.Dropdown>
    </Menu>
  );
}

export function MobileApp() {
  const [tab, setTab] = useState<Tab>('search');
  const run = useApp((s) => s.run);
  const isBusy = useApp(busy);
  const opened = useApp((s) => s.opened);
  const autorun = useApp((s) => s.autorun);
  const live = useApp((s) => s.live.length);

  // Tapping a job opens it; so does "Getting started" in the menu (the Job tab without a job).
  useEffect(() => {
    if (opened) setTab('job');
  }, [opened]);

  const search = () => {
    setTab('jobs');
    void findJobs();
  };
  const draft = () => {
    setTab('activity');
    void autoDraft();
  };

  return (
    <div className="app mobile">
      <Group className="header mobile-header" justify="space-between" wrap="nowrap" px="sm" gap="xs">
        <Group gap={8} wrap="nowrap">
          <Logo size={28} />
          <div>
            <Text fw={700} lh={1.1}>Job Hunter</Text>
            {autorun === 'on' && <Badge size="xs" variant="dot">Auto-run on</Badge>}
          </div>
        </Group>
        <Group gap={4} wrap="nowrap">
          {isBusy && (
            <Button size="xs" color="red" variant="light" leftSection={<IconPlayerStopFilled size={14} />}
              onClick={() => void stopRun()}>Stop</Button>
          )}
          <MobileMenu />
        </Group>
      </Group>

      {(tab === 'search' || tab === 'jobs') && (
        <Group className="mobile-actions" gap="xs" wrap="nowrap" grow>
          <Button leftSection={<IconSearch size={17} />} onClick={search}
            loading={run?.what.startsWith('Searching')} disabled={isBusy && !run?.what.startsWith('Searching')}>
            Find jobs
          </Button>
          <Button variant="light" leftSection={<IconSend size={17} />} onClick={draft} disabled={isBusy}>
            Auto-draft
          </Button>
        </Group>
      )}

      <main className="mobile-body">
        {tab === 'search' && <Sidebar />}
        {tab === 'jobs' && <JobList />}
        {tab === 'job' && <div className="pane"><JobDetail /></div>}
        {tab === 'activity' && <ActivityLog />}
      </main>

      <nav className="tabbar" aria-label="Screens">
        {TABS.map(({ id, label, icon: Icon }) => (
          <UnstyledButton key={id} className={`tab${tab === id ? ' active' : ''}`} onClick={() => setTab(id)}
            aria-current={tab === id ? 'page' : undefined}>
            <Icon size={22} />
            <span>{label}</span>
            {id === 'jobs' && run?.what.startsWith('Searching') && live > 0 && <span className="tab-count">{live}</span>}
            {id === 'activity' && isBusy && <span className="tab-dot" />}
          </UnstyledButton>
        ))}
      </nav>
    </div>
  );
}
