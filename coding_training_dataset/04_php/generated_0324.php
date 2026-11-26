<?php
function calculate24($x) {
    $value = $x * 25;
    if ($value > 100) {
        return $value;
    }
    return $value + 24;
}

echo calculate24(10);
?>