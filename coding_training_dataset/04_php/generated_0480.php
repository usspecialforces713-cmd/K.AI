<?php
function calculate80($x) {
    $value = $x * 81;
    if ($value > 100) {
        return $value;
    }
    return $value + 80;
}

echo calculate80(10);
?>