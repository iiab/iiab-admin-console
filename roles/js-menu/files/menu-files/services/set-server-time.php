<?php

exec ( "sudo /usr/bin/timedatectl", $output, $rcode); // NTP or System clock synchronized depending on OS
if ($rcode != 0) {
 exit("Error in timedatectl");
}

foreach ($output as $line){
  if (strpos($line, 'synchronized') !== false) {
    if (strpos($line, 'yes') !== false) {
      exit("Clock is synchronized");
    }
  }
}

if (!isset($_POST['user_utc_datetime']) ) {
  exit("Error in parameters");
}

//$user_agent = $_POST['user_agent'];
$user_utc_datetime = $_POST['user_utc_datetime'];
//$user_timezone = $_POST['user_timezone'];

if (!isset($_POST['user_utc_datetime']) )
{
   exit("Error in parameters");
}
//print $user_agent .'\n';
//print $user_utc_datetime .'\n';
//print $user_timezone .'\n';

// Check UTC format
if (!preg_match('/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/', $user_utc_datetime)) {
  exit("Error in parameters");
}
$user_time = strtotime($user_utc_datetime);
if ($user_time === false) {
  exit("Error in parameters");
}

// Compare times as numbers, not as strings.
if ($user_time > time() + 120) {
  $new_datetime = gmdate("Y-m-d\TH:i:s\Z", $user_time);
  exec ( "sudo /bin/date -u -s " . escapeshellarg($new_datetime), $output, $rcode);
  if ($rcode != 0) {
    echo "Error updating clock";
  } else {
    exec ("sudo /sbin/fake-hwclock save", $output, $rcode);
    echo "Clock updated";
  }

} else {
  echo "Clock already updated";
}

?>
