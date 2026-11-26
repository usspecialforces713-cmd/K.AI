<?php
$users = ["Alice", "Bob", "Charlie"];

foreach ($users as $user) {
    echo htmlspecialchars($user) . "<br>";
}
?>